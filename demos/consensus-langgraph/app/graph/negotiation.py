from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from app.agents.suite import AgentSuite, invoke_with_scenario
from app.domain.ranking import build_scoreboard, select_best_consensus, select_best_score
from app.domain.schemas import NegotiationResult, PublicPriorResult, RoundRecord, UserProfile
from app.domain.scenarios import ScenarioId
from app.graph.state import EvaluationTaskState, NegotiationState
from app.graph.task_retry import ModelTaskError, run_model_task


def initial_negotiation_state(
    topic: str,
    profiles: dict[str, UserProfile],
    max_agent_rounds: int,
    prior_results: list[PublicPriorResult] | None = None,
    scenario: ScenarioId = "dinner",
) -> NegotiationState:
    active_ids = [user_id for user_id, profile in profiles.items() if profile.participation_mode == "active"]
    return {
        "scenario": scenario,
        "topic": topic,
        "profiles": profiles,
        "active_user_ids": active_ids,
        "agent_round": 0,
        "max_agent_rounds": max_agent_rounds,
        "proposals": [],
        "evaluations": [],
        "history": [],
        "prior_results": [item.model_copy(deep=True) for item in (prior_results or [])],
        "best_result": None,
        "status": "ready",
    }


def build_negotiation_graph(suite: AgentSuite):
    def prepare_round(state: NegotiationState):
        agent_round = state["agent_round"] + 1
        get_stream_writer()({"type": "round_started", "agent_round": agent_round})
        return {"agent_round": agent_round, "status": "proposing"}

    def generate_proposals(state: NegotiationState):
        writer = get_stream_writer()
        agent_round = state["agent_round"]
        concession_level = max(0, agent_round - 1)

        def run_agent(user_id: str):
            profile = state["profiles"][user_id].model_copy(deep=True)
            buffered_parts: list[str] = []
            for attempt in range(2):
                try:
                    return invoke_with_scenario(
                        suite.generate_proposal_stream,
                        state["topic"],
                        profile,
                        [item.model_copy(deep=True) for item in state["history"]],
                        [item.model_copy(deep=True) for item in state["prior_results"]],
                        concession_level,
                        agent_round,
                        buffered_parts.append,
                        scenario=state["scenario"],
                    )
                except Exception as error:
                    if attempt:
                        raise ModelTaskError(
                            "提案生成", profile.user_id, profile.name
                        ) from error
                    buffered_parts.clear()
            raise RuntimeError("Agent 提案生成失败")

        for user_id in state["active_user_ids"]:
            profile = state["profiles"][user_id]
            writer(
                {
                    "type": "agent_started",
                    "user_id": profile.user_id,
                    "name": profile.name,
                    "agent_round": agent_round,
                    "concession_level": concession_level,
                }
            )

        proposals_by_user = {}
        with ThreadPoolExecutor(max_workers=min(12, len(state["active_user_ids"]))) as executor:
            futures = {
                executor.submit(run_agent, user_id): user_id
                for user_id in state["active_user_ids"]
            }
            for future in as_completed(futures):
                proposals_by_user[futures[future]] = future.result()
        current = [proposals_by_user[user_id] for user_id in state["active_user_ids"]]

        chunk_size = 4
        longest = max((len(item.spoken_text) for item in current), default=0)
        for offset in range(0, longest, chunk_size):
            for proposal in current:
                delta = proposal.spoken_text[offset:offset + chunk_size]
                if delta:
                    writer(
                        {
                            "type": "proposal_delta",
                            "user_id": proposal.author_user_id,
                            "agent_round": agent_round,
                            "delta": delta,
                        }
                    )
        for proposal in current:
            writer({"type": "proposal_completed", "proposal": proposal.model_dump()})
        writer({"type": "evaluation_phase_started", "agent_round": agent_round})
        return {"proposals": current, "status": "evaluating"}

    def dispatch_evaluations(state: NegotiationState):
        current = sorted(
            [proposal for proposal in state["proposals"] if proposal.agent_round == state["agent_round"]],
            key=lambda item: state["active_user_ids"].index(item.author_user_id),
        )
        return [
            Send(
                "evaluate_proposals",
                {
                    "scenario": state["scenario"],
                    "topic": state["topic"],
                    "profile": state["profiles"][user_id].model_copy(deep=True),
                    "proposals": [item.model_copy(deep=True) for item in current],
                },
            )
            for user_id in state["active_user_ids"]
        ]

    def evaluate_proposals(task: EvaluationTaskState):
        profile = task["profile"]
        evaluations = run_model_task(
            lambda: invoke_with_scenario(
                suite.evaluate,
                task["topic"],
                profile,
                task["proposals"],
                scenario=task["scenario"],
            ),
            stage="交叉评分",
            user_id=profile.user_id,
            display_name=profile.name,
        )
        get_stream_writer()(
            {
                "type": "evaluation_completed",
                "user_id": profile.user_id,
                "evaluations": [item.model_dump() for item in evaluations],
            }
        )
        return {"evaluations": evaluations}

    def rank_round(state: NegotiationState):
        current_proposals = [item for item in state["proposals"] if item.agent_round == state["agent_round"]]
        proposal_ids = {item.id for item in current_proposals}
        current_evaluations = [item for item in state["evaluations"] if item.proposal_id in proposal_ids]
        scoreboard = build_scoreboard(current_proposals, current_evaluations, state["active_user_ids"])
        record = RoundRecord(
            agent_round=state["agent_round"],
            proposals=current_proposals,
            evaluations=current_evaluations,
            scoreboard=scoreboard,
        )
        combined_history = [*state["history"], record]
        consensus = select_best_consensus(scoreboard)
        if consensus:
            result = NegotiationResult(
                proposal=consensus.proposal,
                source="agent_consensus",
                agent_round=state["agent_round"],
                history=combined_history,
            )
            return {"history": [record], "best_result": result, "status": "complete"}

        rejected_reasons = [
            f"{item.agent_id} 拒绝方案 {item.proposal_id}"
            for item in current_evaluations
            if item.decision == "reject"
        ]
        if state["agent_round"] >= state["max_agent_rounds"]:
            all_scores = [score for round_item in combined_history for score in round_item.scoreboard]
            best = select_best_score(all_scores)
            result = NegotiationResult(
                proposal=best.proposal,
                source="agent_history_best",
                agent_round=state["agent_round"],
                history=combined_history,
                unresolved_conflicts=list(dict.fromkeys(rejected_reasons)),
            )
            return {"history": [record], "best_result": result, "status": "complete"}
        return {
            "history": [record],
            "status": "continue",
        }

    def archive_round(state: NegotiationState):
        get_stream_writer()({"type": "round_completed", "round": state["history"][-1].model_dump()})
        return {}

    def route_after_rank(state: NegotiationState):
        return END if state["status"] == "complete" else "prepare_round"

    builder = StateGraph(NegotiationState)
    builder.add_node("prepare_round", prepare_round)
    builder.add_node("generate_proposals", generate_proposals)
    builder.add_node("evaluate_proposals", evaluate_proposals)
    builder.add_node("rank_round", rank_round)
    builder.add_node("archive_round", archive_round)
    builder.add_edge(START, "prepare_round")
    builder.add_edge("prepare_round", "generate_proposals")
    builder.add_conditional_edges("generate_proposals", dispatch_evaluations, ["evaluate_proposals"])
    builder.add_edge("evaluate_proposals", "rank_round")
    builder.add_edge("rank_round", "archive_round")
    builder.add_conditional_edges("archive_round", route_after_rank, ["prepare_round", END])
    return builder.compile()
