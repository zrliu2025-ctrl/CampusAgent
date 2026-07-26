from __future__ import annotations

from collections import defaultdict

from app.domain.schemas import Evaluation, HumanCycleRecord, NegotiationResult, Proposal, ProposalScore


ACCEPTABLE = {"agree", "accept"}


def build_scoreboard(
    proposals: list[Proposal],
    evaluations: list[Evaluation],
    active_user_ids: list[str],
) -> list[ProposalScore]:
    by_proposal: dict[str, list[Evaluation]] = defaultdict(list)
    for evaluation in evaluations:
        by_proposal[evaluation.proposal_id].append(evaluation)

    scores: list[ProposalScore] = []
    active_set = set(active_user_ids)
    for proposal in proposals:
        items = [item for item in by_proposal[proposal.id] if item.agent_id in active_set]
        by_agent = {item.agent_id: item for item in items}
        reject_count = sum(
            1
            for user_id in active_user_ids
            if user_id not in by_agent or by_agent[user_id].decision == "reject"
        )
        agree_count = sum(1 for item in items if item.decision == "agree")
        acceptable_count = sum(1 for item in items if item.decision == "accept")
        accept_count = agree_count + acceptable_count
        satisfaction = [item.satisfaction for item in items]
        scores.append(
            ProposalScore(
                proposal=proposal,
                agree_count=agree_count,
                acceptable_count=acceptable_count,
                reject_count=reject_count,
                average_satisfaction=(sum(satisfaction) / len(satisfaction)) if satisfaction else 0,
                minimum_satisfaction=min(satisfaction) if satisfaction else 0,
                is_consensus=reject_count == 0 and accept_count == len(active_user_ids),
            )
        )
    return scores


def ranking_key(score: ProposalScore) -> tuple[int, int, float, int, int]:
    return (
        score.reject_count,
        -score.accept_count,
        -score.average_satisfaction,
        -score.minimum_satisfaction,
        score.proposal.agent_round,
    )


def select_best_score(scores: list[ProposalScore]) -> ProposalScore:
    if not scores:
        raise ValueError("至少需要一个方案才能排序")
    return min(scores, key=ranking_key)


def select_best_consensus(scores: list[ProposalScore]) -> ProposalScore | None:
    candidates = [score for score in scores if score.is_consensus]
    if not candidates:
        return None
    return min(candidates, key=ranking_key)


def select_best_human_cycle(records: list[HumanCycleRecord]) -> NegotiationResult:
    if not records:
        raise ValueError("至少需要一条用户校准记录")

    def cycle_key(record: HumanCycleRecord):
        rejects = sum(item.decision == "reject" for item in record.decisions)
        accepts = sum(item.decision == "accept" for item in record.decisions)
        timeouts = sum(item.decision == "timeout" for item in record.decisions)
        selected_score = next(
            (
                score
                for round_item in record.result.history
                for score in round_item.scoreboard
                if record.result.proposal and score.proposal.id == record.result.proposal.id
            ),
            None,
        )
        agent_key = ranking_key(selected_score) if selected_score else (999, 0, 0.0, 0, 999)
        return (rejects, -accepts, timeouts, *agent_key, record.human_cycle)

    return min(records, key=cycle_key).result
