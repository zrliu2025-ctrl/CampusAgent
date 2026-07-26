from app.domain.participation import apply_feedback
from app.domain.ranking import build_scoreboard, select_best_human_cycle, select_best_score
from app.domain.schemas import Evaluation, HumanCycleRecord, HumanDecision, NegotiationResult, Proposal, RoundRecord, UserProfile


def proposal(proposal_id: str, round_index: int = 1) -> Proposal:
    return Proposal(
        id=proposal_id,
        author_user_id="a",
        title=proposal_id,
        explanation=f"{proposal_id}的测试理由",
        plan=proposal_id,
        summary=proposal_id,
        agent_round=round_index,
    )


def test_historical_best_prefers_fewer_rejects_before_average_score():
    blocked = proposal("blocked")
    acceptable = proposal("acceptable")
    evaluations = [
        Evaluation(agent_id="a", proposal_id="blocked", decision="agree", satisfaction=100),
        Evaluation(agent_id="b", proposal_id="blocked", decision="reject", satisfaction=90),
        Evaluation(agent_id="a", proposal_id="acceptable", decision="can_accept", satisfaction=72),
        Evaluation(agent_id="b", proposal_id="acceptable", decision="can_accept", satisfaction=70),
    ]

    best = select_best_score(build_scoreboard([blocked, acceptable], evaluations, ["a", "b"]))

    assert best.proposal.id == "acceptable"


def test_candidate_consensus_requires_every_active_agent_to_accept():
    candidate = proposal("candidate")
    evaluations = [
        Evaluation(agent_id="a", proposal_id="candidate", decision="agree", satisfaction=95),
        Evaluation(agent_id="b", proposal_id="candidate", decision="reject", satisfaction=20),
    ]

    score = build_scoreboard([candidate], evaluations, ["a", "b"])[0]

    assert score.is_consensus is False


def test_scoreboard_splits_agree_accept_and_reject_counts():
    candidate = proposal("candidate")
    evaluations = [
        Evaluation(agent_id="a", proposal_id="candidate", decision="agree", satisfaction=95),
        Evaluation(agent_id="b", proposal_id="candidate", decision="accept", satisfaction=75),
        Evaluation(agent_id="c", proposal_id="candidate", decision="reject", satisfaction=20),
    ]

    score = build_scoreboard([candidate], evaluations, ["a", "b", "c"])[0]

    assert score.agree_count == 1
    assert score.acceptable_count == 1
    assert score.accept_count == 2
    assert score.reject_count == 1


def test_silent_user_rejection_becomes_active_and_updates_intent_summary_once():
    profile = UserProfile(
        user_id="c",
        participation_mode="silent_accept",
        intent_summary="希望七点后开始",
    )

    updated = apply_feedback(profile, "其实我不想吃火锅")
    updated = apply_feedback(updated, "  其实我不想吃火锅  ")

    assert updated.participation_mode == "active"
    assert "希望七点后开始" in updated.intent_summary
    assert updated.intent_summary.count("其实我不想吃火锅") == 1
    assert profile.participation_mode == "silent_accept"
    assert profile.intent_summary == "希望七点后开始"


def test_repeated_multiline_feedback_merges_each_nonempty_line_once():
    profile = UserProfile(user_id="c", intent_summary="已有诉求")

    updated = apply_feedback(profile, "补充一\n补充二")
    updated = apply_feedback(updated, "补充一\n补充二")

    assert updated.intent_summary.splitlines() == ["已有诉求", "补充一", "补充二"]


def test_global_history_prefers_fewer_human_rejections_before_agent_score():
    high = proposal("high")
    lower = proposal("lower")
    high_scores = build_scoreboard(
        [high],
        [
            Evaluation(agent_id="a", proposal_id="high", decision="agree", satisfaction=100),
            Evaluation(agent_id="b", proposal_id="high", decision="agree", satisfaction=100),
        ],
        ["a", "b"],
    )
    lower_scores = build_scoreboard(
        [lower],
        [
            Evaluation(agent_id="a", proposal_id="lower", decision="can_accept", satisfaction=70),
            Evaluation(agent_id="b", proposal_id="lower", decision="can_accept", satisfaction=70),
        ],
        ["a", "b"],
    )
    records = [
        HumanCycleRecord(
            human_cycle=1,
            result=NegotiationResult(proposal=high, source="agent_consensus", agent_round=1, history=[RoundRecord(agent_round=1, proposals=[high], scoreboard=high_scores)]),
            decisions=[
                HumanDecision(user_id="a", decision="reject"),
                HumanDecision(user_id="b", decision="reject"),
            ],
        ),
        HumanCycleRecord(
            human_cycle=2,
            result=NegotiationResult(proposal=lower, source="agent_consensus", agent_round=1, history=[RoundRecord(agent_round=1, proposals=[lower], scoreboard=lower_scores)]),
            decisions=[
                HumanDecision(user_id="a", decision="accept"),
                HumanDecision(user_id="b", decision="reject"),
            ],
        ),
    ]

    assert select_best_human_cycle(records).proposal.id == "lower"
