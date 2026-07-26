from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from app.agents.suite import AgentSuite, invoke_with_scenario
from app.domain.ranking import select_best_human_cycle
from app.domain.scenarios import ScenarioId, get_scenario
from app.domain.schemas import (
    FinalResult,
    HumanCycleRecord,
    HumanDecision,
    NegotiationResult,
    ParticipantInput,
    PublicHumanDecisionCounts,
    PublicPriorResult,
    PublicScoreboardMetrics,
    UserProfile,
)
from app.graph.negotiation import build_negotiation_graph, initial_negotiation_state
from app.graph.state import DinnerState
from app.graph.task_retry import ModelTaskError, run_model_task


def _project_prior_result(record: HumanCycleRecord) -> PublicPriorResult:
    proposal = record.result.proposal
    proposal_id = proposal.id if proposal else None
    score = next(
        (
            item
            for round_record in record.result.history
            for item in round_record.scoreboard
            if item.proposal.id == proposal_id
        ),
        None,
    )
    public_reasons = list(
        dict.fromkeys(
            item.public_reason
            for round_record in record.result.history
            for item in round_record.evaluations
            if item.proposal_id == proposal_id and item.public_reason
        )
    )
    decision_counts = PublicHumanDecisionCounts(
        accept=sum(item.decision == "accept" for item in record.decisions),
        reject=sum(item.decision == "reject" for item in record.decisions),
        timeout=sum(item.decision == "timeout" for item in record.decisions),
    )
    scoreboard = None
    if score:
        scoreboard = PublicScoreboardMetrics(
            proposal_id=score.proposal.id,
            agree_count=score.agree_count,
            acceptable_count=score.acceptable_count,
            reject_count=score.reject_count,
            average_satisfaction=score.average_satisfaction,
            minimum_satisfaction=score.minimum_satisfaction,
            is_consensus=score.is_consensus,
        )
    return PublicPriorResult(
        human_cycle=record.human_cycle,
        agent_round=record.result.agent_round,
        source=record.result.source,
        best_proposal=proposal.model_copy(deep=True) if proposal else None,
        best_proposer_user_id=proposal.author_user_id if proposal else None,
        human_decision_counts=decision_counts,
        scoreboard=scoreboard,
        public_evaluation_summary=public_reasons,
    )


def initial_parent_state(
    session_id: str,
    topic: str,
    participants: list[ParticipantInput],
    max_agent_rounds: int,
    max_human_cycles: int,
    scenario: ScenarioId = "dinner",
) -> DinnerState:
    return {
        "session_id": session_id,
        "scenario": scenario,
        "topic": topic,
        "participants": participants,
        "profiles": {},
        "human_cycle": 1,
        "max_human_cycles": max_human_cycles,
        "max_agent_rounds": max_agent_rounds,
        "negotiation_runs": [],
        "current_result": None,
        "human_decisions": {},
        "human_history": [],
        "final_result": None,
        "status": "created",
        "errors": [],
    }


def build_parent_graph(suite: AgentSuite, checkpointer=None):
    negotiation_graph = build_negotiation_graph(suite)

    def extract_profiles(state: DinnerState):
        writer = get_stream_writer()
        participants = state["participants"]
        total = len(participants)
        with ThreadPoolExecutor(max_workers=min(12, len(state["participants"]))) as executor:
            futures = {}
            for participant in participants:
                writer(
                    {
                        "type": "profile_started",
                        "user_id": participant.user_id,
                        "name": participant.name,
                        "total": total,
                    }
                )
                future = executor.submit(
                    invoke_with_scenario,
                    suite.generate_profile,
                    participant,
                    state["topic"],
                    scenario=state["scenario"],
                )
                futures[future] = participant
            generated = []
            for completed, future in enumerate(as_completed(futures), start=1):
                profile = future.result()
                generated.append(profile)
                writer(
                    {
                        "type": "profile_completed",
                        "profile": profile.model_dump(),
                        "completed": completed,
                        "total": total,
                    }
                )
        return {"profiles": {profile.user_id: profile for profile in generated}, "status": "awaiting_profiles"}

    def await_profile_confirmation(state: DinnerState):
        response = interrupt(
            {"type": "profile_confirmation", "profiles": [item.model_dump() for item in state["profiles"].values()]}
        )
        confirmed = [UserProfile.model_validate(item) for item in response.get("profiles", [])]
        return {"profiles": {item.user_id: item for item in confirmed}, "status": "profiles_confirmed"}

    def await_revised_profile_confirmation(state: DinnerState):
        response = interrupt(
            {
                "type": "profile_reconfirmation",
                "human_cycle": state["human_cycle"],
                "profiles": [item.model_dump() for item in state["profiles"].values()],
            }
        )
        confirmed = [UserProfile.model_validate(item) for item in response.get("profiles", [])]
        return {
            "profiles": {item.user_id: item for item in confirmed},
            "status": "revised_profiles_confirmed",
        }

    def validate_profiles(state: DinnerState):
        expected_ids = {participant.user_id for participant in state["participants"]}
        if set(state["profiles"]) != expected_ids:
            raise ValueError("确认后的画像身份集合必须与会话参与者完全一致")
        if not any(profile.explicit_proposal for profile in state["profiles"].values()):
            example = get_scenario(state["scenario"]).initial_proposal_example
            raise ValueError(f"至少一名用户需要提出明确初始方案，例如：{example}")
        return {}

    def run_negotiation(state: DinnerState):
        writer = get_stream_writer()
        result = None
        for mode, payload in negotiation_graph.stream(
            initial_negotiation_state(
                state["topic"],
                state["profiles"],
                state["max_agent_rounds"],
                prior_results=[_project_prior_result(item) for item in state["human_history"]],
                scenario=state["scenario"],
            ),
            {
                "recursion_limit": max(30, state["max_agent_rounds"] * 10),
                "max_concurrency": 12,
            },
            stream_mode=["custom", "values"],
        ):
            if mode == "custom":
                writer({**payload, "human_cycle": state["human_cycle"]})
            else:
                result = payload
        if not result or not result.get("best_result"):
            raise RuntimeError("Agent 协商未生成结果")
        current: NegotiationResult = result["best_result"].model_copy(
            update={"human_cycle": state["human_cycle"]}
        )
        writer(
            {
                "type": "human_confirmation_required",
                "human_cycle": state["human_cycle"],
                "result": current.model_dump(),
            }
        )
        return {
            "current_result": current,
            "negotiation_runs": [*state["negotiation_runs"], current],
            "status": "awaiting_humans",
        }

    def await_human_confirmation(state: DinnerState):
        current = state["current_result"]
        response = interrupt(
            {
                "type": "human_confirmation",
                "human_cycle": state["human_cycle"],
                "proposal": current.proposal.model_dump() if current and current.proposal else None,
                "participants": [item.model_dump() for item in state["participants"]],
            }
        )
        submitted = {
            item.user_id: item
            for item in (HumanDecision.model_validate(raw) for raw in response.get("decisions", []))
        }
        normalized = {
            item.user_id: submitted.get(item.user_id, HumanDecision(user_id=item.user_id, decision="timeout"))
            for item in state["participants"]
        }
        return {"human_decisions": normalized}

    def process_human_decisions(state: DinnerState):
        rejected = [item for item in state["human_decisions"].values() if item.decision == "reject"]
        current_record = HumanCycleRecord(
            human_cycle=state["human_cycle"],
            result=state["current_result"],
            decisions=list(state["human_decisions"].values()),
        )
        combined_human_history = [*state["human_history"], current_record]
        if not rejected:
            return {
                "human_history": combined_human_history,
                "final_result": FinalResult(
                    status="consensus",
                    proposal=state["current_result"].proposal if state["current_result"] else None,
                    human_cycle=state["human_cycle"],
                    reached_human_consensus=True,
                ),
                "status": "complete",
            }

        if state["human_cycle"] >= state["max_human_cycles"]:
            best_result = select_best_human_cycle(combined_human_history)
            return {
                "human_history": combined_human_history,
                "final_result": FinalResult(
                    status="human_limit_reached",
                    proposal=best_result.proposal,
                    human_cycle=best_result.human_cycle,
                    reached_human_consensus=False,
                    unresolved_conflicts=[item.feedback or "用户明确拒绝" for item in rejected],
                ),
                "status": "complete",
            }

        writer = get_stream_writer()
        updated_profiles = dict(state["profiles"])
        total = len(rejected)

        def revise(decision: HumanDecision):
            profile = updated_profiles[decision.user_id].model_copy(deep=True)
            return run_model_task(
                lambda: invoke_with_scenario(
                    suite.revise_profile,
                    profile,
                    decision.feedback,
                    state["topic"],
                    scenario=state["scenario"],
                ),
                stage="画像更新",
                user_id=profile.user_id,
                display_name=profile.name,
            )

        with ThreadPoolExecutor(max_workers=min(12, len(rejected))) as executor:
            futures = {}
            for decision in rejected:
                writer(
                    {
                        "type": "profile_revision_started",
                        "user_id": decision.user_id,
                        "total": total,
                    }
                )
                future = executor.submit(revise, decision)
                futures[future] = decision.user_id
            for completed, future in enumerate(as_completed(futures), start=1):
                try:
                    profile = future.result()
                except ModelTaskError as error:
                    writer(
                        {
                            "type": "profile_revision_failed",
                            "user_id": error.user_id,
                            "message": error.public_message,
                            "total": total,
                        }
                    )
                    raise
                updated_profiles[profile.user_id] = profile
                writer(
                    {
                        "type": "profile_revision_completed",
                        "profile": profile.model_dump(),
                        "completed": completed,
                        "total": total,
                    }
                )
        return {
            "human_history": combined_human_history,
            "profiles": updated_profiles,
            "human_cycle": state["human_cycle"] + 1,
            "current_result": None,
            "human_decisions": {},
            "status": "awaiting_revised_profiles",
        }

    def route_after_humans(state: DinnerState):
        return END if state["final_result"] else "await_revised_profile_confirmation"

    builder = StateGraph(DinnerState)
    builder.add_node("extract_profiles", extract_profiles)
    builder.add_node("await_profile_confirmation", await_profile_confirmation)
    builder.add_node("await_revised_profile_confirmation", await_revised_profile_confirmation)
    builder.add_node("validate_profiles", validate_profiles)
    builder.add_node("run_negotiation", run_negotiation)
    builder.add_node("await_human_confirmation", await_human_confirmation)
    builder.add_node("process_human_decisions", process_human_decisions)
    builder.add_edge(START, "extract_profiles")
    builder.add_edge("extract_profiles", "await_profile_confirmation")
    builder.add_edge("await_profile_confirmation", "validate_profiles")
    builder.add_edge("validate_profiles", "run_negotiation")
    builder.add_edge("run_negotiation", "await_human_confirmation")
    builder.add_edge("await_human_confirmation", "process_human_decisions")
    builder.add_conditional_edges(
        "process_human_decisions", route_after_humans, ["await_revised_profile_confirmation", END]
    )
    builder.add_edge("await_revised_profile_confirmation", "validate_profiles")
    return builder.compile(checkpointer=checkpointer)
