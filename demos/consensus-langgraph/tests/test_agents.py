import inspect

import pytest

from app.agents.evaluation_agent import EvaluationAgent, EvaluationBatch
from app.agents.profile_agent import ProfileAgent
from app.agents.proposal_agent import ProposalAgent, SYSTEM_PROMPT
from app.agents.proposal_stream import STREAM_SYSTEM_PROMPT
from app.agents.suite import MockAgentSuite
from app.domain.participation import apply_feedback
from app.domain.schemas import (
    Evaluation,
    ParticipantInput,
    Proposal,
    ProposalScore,
    PublicHumanDecisionCounts,
    PublicPriorResult,
    PublicScoreboardMetrics,
    RoundRecord,
    UserProfile,
)


PROFILE_FIELDS = {
    "user_id",
    "name",
    "participation_mode",
    "explicit_proposal",
    "intent_summary",
    "public_preferences",
    "tolerable_constraints",
    "hard_constraints",
    "model_profile",
    "model_override",
}


@pytest.mark.parametrize("prompt", [SYSTEM_PROMPT, STREAM_SYSTEM_PROMPT])
def test_proposal_prompts_require_concrete_answers_to_every_topic_question(prompt):
    for phrase in (
        "逐项回答",
        "topic",
        "具体答案",
        "待确认",
        "待协商",
        "可协商候选",
        "不得把候选描述成用户原本的偏好",
    ):
        assert phrase in prompt

LEGACY_PROFILE_FIELDS = {
    "private_context",
    "concession_ladder",
    "disclosure_rules",
    "inferred_items",
    "tolerance",
    "concessions",
}

PARTICIPATION_BOUNDARIES = [
    ("都可以", "silent_accept"),
    ("都行", "silent_accept"),
    ("随便", "silent_accept"),
    ("时间预算吃什么都可以", "silent_accept"),
    ("都可以，但是预算别太高", "active"),
    ("都可以，晚上有空", "active"),
    ("都可以，中午有空", "active"),
    ("都可以，早上有空", "active"),
    ("都可以，香菜除外", "active"),
    ("都可以，但我不同意吃火锅", "active"),
    ("都可以，但我反对吃火锅", "active"),
    ("都可以，底线是不吃辣", "active"),
    ("都可以，只要清真", "active"),
    ("都可以，离公司近点就行", "active"),
]


class FakeStructuredModel:
    def __init__(self):
        self.calls = []

    def invoke_structured(self, schema, system_prompt, user_prompt):
        self.calls.append((schema, system_prompt, user_prompt))
        if schema is UserProfile:
            return UserProfile(
                user_id="c",
                name="小陈",
                participation_mode="silent_accept",
                explicit_proposal=None,
                intent_summary="接受任意可行方案",
                public_preferences=[],
                tolerable_constraints=[],
                hard_constraints=[],
                model_profile=None,
                model_override=None,
            )
        if schema is Proposal:
            return Proposal(
                id="ignored",
                author_user_id="ignored",
                title="七点火锅",
                cuisine="火锅",
                start_time="19:00",
                budget="80 元以内",
                explanation="预算与时间需要折中。",
                plan="19:00吃火锅，人均预算80 元以内。",
                summary="模型返回的旧摘要",
                spoken_text="模型返回的旧发言",
            )
        if schema is EvaluationBatch:
            return EvaluationBatch(
                evaluations=[
                    Evaluation(agent_id="ignored", proposal_id="p1", decision="agree", satisfaction=90),
                    Evaluation(agent_id="ignored", proposal_id="p2", decision="can_accept", satisfaction=75),
                ]
            )
        raise AssertionError(schema)


class ActiveProfileModel(FakeStructuredModel):
    def invoke_structured(self, schema, system_prompt, user_prompt):
        self.calls.append((schema, system_prompt, user_prompt))
        return UserProfile(
            user_id="wrong",
            name="wrong",
            participation_mode="active",
            explicit_proposal="模型误判为提案",
        )


class EmptySectionProposalModel(FakeStructuredModel):
    def invoke_structured(self, schema, system_prompt, user_prompt):
        self.calls.append((schema, system_prompt, user_prompt))
        return Proposal(
            id="ignored",
            author_user_id="ignored",
            title="不完整方案",
            cuisine="火锅",
            start_time="19:00",
            budget="80元",
            explanation="",
            plan="",
            summary="旧字段占位",
        )


class GreetingProposalModel(FakeStructuredModel):
    def __init__(self, explanation="大家好，预算与时间需要折中。", plan="19:00吃火锅，人均预算80元。"):
        super().__init__()
        self.explanation = explanation
        self.plan = plan

    def invoke_structured(self, schema, system_prompt, user_prompt):
        self.calls.append((schema, system_prompt, user_prompt))
        return Proposal(
            id="ignored",
            author_user_id="ignored",
            title="问候开场方案",
            cuisine="火锅",
            start_time="19:00",
            budget="80元",
            explanation=self.explanation,
            plan=self.plan,
            summary="ignored",
        )


class GenericPendingProposalModel(FakeStructuredModel):
    def invoke_structured(self, schema, system_prompt, user_prompt):
        self.calls.append((schema, system_prompt, user_prompt))
        return Proposal(
            id="ignored",
            author_user_id="ignored",
            title="待确认方案",
            cuisine="待确认",
            start_time="待确认",
            budget="待确认",
            explanation="当前公开信息不足。",
            plan="餐饮类型、时间和预算均待确认。",
            summary="ignored",
        )


class DormProposalModel(FakeStructuredModel):
    def invoke_structured(self, schema, system_prompt, user_prompt):
        self.calls.append((schema, system_prompt, user_prompt))
        return Proposal(
            id="ignored",
            author_user_id="ignored",
            title="安静与卫生公约",
            details={"安静时段": "23:00-07:00", "卫生值日": "每周轮换"},
            explanation="兼顾休息和公共区域维护。",
            plan="23:00 后保持安静；卫生值日每周轮换一次。",
            summary="ignored",
        )


def test_profile_agent_preserves_participant_identity_and_model_settings():
    model = FakeStructuredModel()
    participant = ParticipantInput(
        user_id="c",
        name="小陈",
        input_text="都可以",
        model_profile="balanced",
        model_override="provider/model",
    )

    profile = ProfileAgent(model).generate(participant, "今晚聚餐")

    assert profile.user_id == "c"
    assert profile.name == "小陈"
    assert profile.model_profile == "balanced"
    assert profile.model_override == "provider/model"
    assert profile.participation_mode == "silent_accept"


def test_profile_revision_merges_previous_profile_and_new_human_feedback():
    model = ActiveProfileModel()
    previous = UserProfile(
        user_id="c",
        name="小陈",
        participation_mode="silent_accept",
        intent_summary="原来表示都可以",
        public_preferences=["地点都可以"],
        model_profile="balanced",
        model_override="step-3.7-flash",
    )

    revised = ProfileAgent(model).revise(previous, "其实我不想吃火锅", "今晚聚餐")

    _, system_prompt, user_prompt = model.calls[0]
    payload = __import__("json").loads(user_prompt)
    assert payload["current_confirmed_profile"] == previous.model_dump()
    assert payload["new_feedback"] == "其实我不想吃火锅"
    assert "保留旧画像" in system_prompt
    assert revised.user_id == "c"
    assert revised.name == "小陈"
    assert revised.model_profile == "balanced"
    assert revised.model_override == "step-3.7-flash"
    assert revised.participation_mode == "active"


def test_profile_agent_corrects_unconditional_anything_is_fine_to_silent():
    participant = ParticipantInput(
        user_id="c",
        name="小陈",
        input_text="时间、预算、吃什么都可以",
    )

    profile = ProfileAgent(ActiveProfileModel()).generate(participant, "今晚聚餐")

    assert profile.participation_mode == "silent_accept"
    assert profile.explicit_proposal is None


def test_profile_agent_keeps_anything_is_fine_with_a_constraint_active():
    participant = ParticipantInput(
        user_id="c",
        name="小陈",
        input_text="吃什么都可以，但是预算不能超过 80 元",
    )

    profile = ProfileAgent(ActiveProfileModel()).generate(participant, "今晚聚餐")

    assert profile.participation_mode == "active"


@pytest.mark.parametrize(("input_text", "expected_mode"), PARTICIPATION_BOUNDARIES)
def test_profile_agent_participation_boundaries(input_text, expected_mode):
    profile = ProfileAgent(ActiveProfileModel()).generate(
        ParticipantInput(user_id="c", name="小陈", input_text=input_text),
        "今晚聚餐",
    )

    assert profile.participation_mode == expected_mode


def test_profile_agent_preserves_model_silent_for_non_exact_statement():
    profile = ProfileAgent(FakeStructuredModel()).generate(
        ParticipantInput(user_id="c", name="小陈", input_text="都可以，我会参加"),
        "今晚聚餐",
    )

    assert profile.participation_mode == "silent_accept"


def test_profile_agent_preserves_model_active_for_non_exact_constraint():
    profile = ProfileAgent(ActiveProfileModel()).generate(
        ParticipantInput(user_id="c", name="小陈", input_text="都可以，只要清真"),
        "今晚聚餐",
    )

    assert profile.participation_mode == "active"


def test_profile_prompt_requires_ordered_tolerances_and_inviolable_hard_constraints():
    model = FakeStructuredModel()

    ProfileAgent(model).generate(
        ParticipantInput(user_id="a", name="小安", input_text="首选六点，最晚七点"),
        "今晚聚餐",
    )

    _, system_prompt, _ = model.calls[0]
    assert "tolerable_constraints" in system_prompt
    assert "更容易接受 -> 更难接受" in system_prompt
    assert "hard_constraints" in system_prompt
    assert "任何方案、任何轮次都不得突破" in system_prompt
    assert "普通提案不等于底线" in system_prompt
    assert "18:00 吃火锅，人均 80 元以内" in system_prompt
    assert "hard_constraints=[]" in system_prompt
    assert "18:00之前我在开会没法太早" in system_prompt
    assert "不能早于 18:00" in system_prompt


def test_profile_prompt_forbids_legacy_profile_fields_and_guessing():
    model = FakeStructuredModel()

    ProfileAgent(model).generate(
        ParticipantInput(user_id="a", name="小安", input_text="预算可以商量"),
        "今晚聚餐",
    )

    _, system_prompt, _ = model.calls[0]
    for field in LEGACY_PROFILE_FIELDS:
        assert field in system_prompt
    assert "不得生成" in system_prompt
    assert "不得替用户猜测" in system_prompt
    assert "无法确认就留空" in system_prompt


def test_fake_profile_model_returns_exact_new_profile_shape():
    profile = ProfileAgent(FakeStructuredModel()).generate(
        ParticipantInput(user_id="c", name="小陈", input_text="都可以"),
        "今晚聚餐",
    )

    assert set(profile.model_dump()) == PROFILE_FIELDS


def test_mock_profile_serializes_only_new_fields_with_string_tolerances():
    profile = MockAgentSuite().generate_profile(
        ParticipantInput(user_id="a", name="小安", input_text="18:00 吃火锅，时间可以晚一点"),
        "今晚聚餐",
    )
    serialized = profile.model_dump()

    assert set(serialized) == PROFILE_FIELDS
    assert serialized["tolerable_constraints"]
    assert all(isinstance(item, str) for item in serialized["tolerable_constraints"])


def test_mock_profile_distinguishes_unconditional_silent_from_budget_constraint():
    suite = MockAgentSuite()

    silent = suite.generate_profile(
        ParticipantInput(user_id="a", name="小安", input_text="时间、预算、吃什么都可以"),
        "今晚聚餐",
    )
    constrained = suite.generate_profile(
        ParticipantInput(user_id="b", name="小白", input_text="都可以，但是预算不能超过80元"),
        "今晚聚餐",
    )

    assert silent.participation_mode == "silent_accept"
    assert silent.explicit_proposal is None
    assert constrained.participation_mode == "active"
    assert constrained.hard_constraints == ["预算不能超过 80 元"]


@pytest.mark.parametrize(
    ("input_text", "expected_hard_constraint"),
    [
        ("18:00 吃火锅，人均 80 元以内", None),
        (
            "18:00 吃火锅，人均 80 元以内，18:00之前我在开会没法太早！",
            "不能早于 18:00（18:00 前在开会）",
        ),
    ],
)
def test_mock_profile_uses_semantic_strength_for_hard_constraints(input_text, expected_hard_constraint):
    profile = MockAgentSuite().generate_profile(
        ParticipantInput(user_id="a", name="小安", input_text=input_text),
        "今晚聚餐",
    )

    if expected_hard_constraint is None:
        assert profile.explicit_proposal == input_text
        assert profile.public_preferences == [input_text]
        assert profile.hard_constraints == []
    else:
        assert profile.explicit_proposal == "18:00 吃火锅；人均 80 元以内"
        assert profile.public_preferences == ["18:00 吃火锅；人均 80 元以内"]
        assert profile.hard_constraints == [expected_hard_constraint]


def test_mock_revision_keeps_private_reason_out_of_public_profile_fields():
    suite = MockAgentSuite()
    previous = UserProfile(
        user_id="c",
        name="小陈",
        participation_mode="silent_accept",
        intent_summary="默认参与所有可行方案",
    )

    revised = suite.revise_profile(
        previous,
        "其实我不想吃火锅，而且身体原因不能吃辣",
        "今晚聚餐",
    )

    assert revised.hard_constraints == ["而且身体原因不能吃辣"]
    assert revised.public_preferences == ["其实我不想吃火锅"]
    assert "身体原因" not in revised.intent_summary


@pytest.mark.parametrize(
    "input_text",
    [
        "最好 19:00 吃火锅",
        "希望人均 80 元以内",
        "不太想吃日料",
        "人均预算 80 元以内",
    ],
)
def test_mock_profile_does_not_promote_soft_preferences_to_hard_constraints(input_text):
    profile = MockAgentSuite().generate_profile(
        ParticipantInput(user_id="a", name="小安", input_text=input_text),
        "今晚聚餐",
    )

    assert profile.hard_constraints == []


@pytest.mark.parametrize("input_text", ["我对花生过敏", "必须吃清真餐", "绝对不能吃辣"])
def test_mock_profile_keeps_health_religion_and_explicit_inviolable_constraints(input_text):
    profile = MockAgentSuite().generate_profile(
        ParticipantInput(user_id="a", name="小安", input_text=input_text),
        "今晚聚餐",
    )

    assert profile.hard_constraints


@pytest.mark.parametrize(("input_text", "expected_mode"), PARTICIPATION_BOUNDARIES)
def test_mock_profile_participation_boundaries(input_text, expected_mode):
    profile = MockAgentSuite().generate_profile(
        ParticipantInput(user_id="c", name="小陈", input_text=input_text),
        "今晚聚餐",
    )

    assert profile.participation_mode == expected_mode


def test_mock_profile_does_not_infer_tolerance_from_bare_time_proposal():
    profile = MockAgentSuite().generate_profile(
        ParticipantInput(user_id="a", name="小安", input_text="18:00 吃火锅"),
        "今晚聚餐",
    )

    assert profile.tolerable_constraints == []


@pytest.mark.parametrize(
    ("input_text", "expected_tolerances"),
    [
        ("预算不可以商量", []),
        ("这个时间不能接受", []),
        ("不能吃辣，但地点可以商量", ["地点可以商量"]),
    ],
)
def test_mock_profile_extracts_only_non_negated_tolerance_clauses(input_text, expected_tolerances):
    profile = MockAgentSuite().generate_profile(
        ParticipantInput(user_id="a", name="小安", input_text=input_text),
        "今晚聚餐",
    )

    assert profile.tolerable_constraints == expected_tolerances


def test_proposal_agent_owns_generated_proposal_and_round():
    model = FakeStructuredModel()
    profile = UserProfile(user_id="a", name="小安", explicit_proposal="六点吃火锅")

    proposal = ProposalAgent(model).generate("今晚聚餐", profile, [], [], 1, 2)

    assert proposal.author_user_id == "a"
    assert proposal.agent_round == 2
    assert proposal.id.startswith("r2-a-")
    assert proposal.explanation == "预算与时间需要折中。"
    assert proposal.plan == "19:00吃火锅，人均预算80 元以内。"
    assert proposal.summary == proposal.plan
    assert proposal.spoken_text == f"【解释】{proposal.explanation}\n【方案】{proposal.plan}"
    assert not proposal.spoken_text.startswith(("大家好", "你好", "我是", "先说一下"))


def test_proposal_prompt_contains_all_completed_history_and_public_prior_human_cycles():
    model = FakeStructuredModel()
    profile = UserProfile(
        user_id="a",
        name="小安",
        tolerable_constraints=["可以延后半小时", "可以改吃烤肉"],
    )
    first = RoundRecord(
        agent_round=1,
        proposals=[
            Proposal(
                id="p1",
                author_user_id="b",
                title="七点烤肉",
                explanation="已有方案需要比较。",
                plan="七点吃烤肉",
                summary="七点吃烤肉",
            )
        ],
    )
    second = RoundRecord(
        agent_round=2,
        proposals=[
            Proposal(
                id="p2",
                author_user_id="a",
                title="八点火锅",
                explanation="第二轮公开理由。",
                plan="八点吃火锅",
                summary="八点吃火锅",
                agent_round=2,
            )
        ],
        evaluations=[
            Evaluation(
                agent_id="b",
                proposal_id="p2",
                decision="reject",
                satisfaction=40,
                public_reason="时间仍需调整",
            )
        ],
    )
    prior = PublicPriorResult(
        best_proposal=first.proposals[0],
        best_proposer_user_id="b",
        source="agent_consensus",
        agent_round=1,
        human_cycle=1,
        human_decision_counts=PublicHumanDecisionCounts(accept=1, reject=1),
        scoreboard=PublicScoreboardMetrics(
            proposal_id="p1",
            agree_count=1,
            acceptable_count=1,
            reject_count=0,
            average_satisfaction=82,
            minimum_satisfaction=74,
            is_consensus=True,
        ),
        public_evaluation_summary=["公开评价摘要"],
    )

    ProposalAgent(model).generate("今晚聚餐", profile, [first, second], [prior], 2, 3)

    _, system_prompt, user_prompt = model.calls[0]
    payload = __import__("json").loads(user_prompt)
    assert "explanation" in system_prompt
    assert "plan" in system_prompt
    assert "可公开的决策理由" in system_prompt
    assert "餐饮类型、开始时间和预算" in system_prompt
    assert "待确认" in system_prompt
    assert "不得打招呼" in system_prompt
    assert "不得自我介绍" in system_prompt
    assert "本方案基于画像" in system_prompt
    assert "核心要求" in system_prompt
    assert payload["own_profile"] == profile.model_dump()
    assert payload["available_tolerances"] == ["可以延后半小时", "可以改吃烤肉"]
    assert payload["completed_history"] == [first.model_dump(), second.model_dump()]
    assert payload["prior_human_cycles"] == [prior.model_dump()]
    assert payload["agent_round"] == 3
    assert "personal_memory" not in payload
    assert "profile" not in payload
    assert "available_concessions" not in payload
    assert "previous_round" not in payload
    assert "concession_level" not in payload
    assert "history" not in payload
    assert "prior_results" not in payload


def test_proposal_agent_rejects_empty_real_public_sections():
    with pytest.raises(ValueError, match="explanation.*plan"):
        ProposalAgent(EmptySectionProposalModel()).generate(
            "今晚聚餐",
            UserProfile(user_id="a", name="小安"),
            [],
            [],
            1,
            1,
        )


@pytest.mark.parametrize(
    ("explanation", "plan", "error"),
    [
        ("预算与时间需要折中。", "19:00吃火锅，大家好，人均预算80元。", "问候|自我介绍"),
        ("用户画像显示预算需要折中。", "19:00吃火锅，人均预算80元。", "报告腔"),
        ("预算与时间需要折中。", "19:00吃火锅，人均预算80元。本方案基于公开偏好。", "报告腔"),
    ],
)
def test_proposal_agent_rejects_forbidden_language_in_either_public_section(explanation, plan, error):
    with pytest.raises(ValueError, match=error):
        ProposalAgent(GreetingProposalModel(explanation, plan)).generate(
            "今晚聚餐",
            UserProfile(user_id="a", name="小安"),
            [],
            [],
            1,
            1,
        )


def test_proposal_agent_accepts_generic_pending_confirmation_covering_all_dimensions():
    proposal = ProposalAgent(GenericPendingProposalModel()).generate(
        "今晚聚餐",
        UserProfile(user_id="a", name="小安"),
        [],
        [],
        1,
        1,
    )

    assert "餐饮类型、时间和预算均待确认" in proposal.plan


def test_mock_proposal_has_public_explanation_and_executable_plan_without_greeting():
    proposal = MockAgentSuite().generate_proposal(
        "今晚聚餐",
        UserProfile(user_id="a", name="小安", public_preferences=["想吃火锅"]),
        [],
        [],
        1,
        1,
    )

    assert proposal.explanation
    assert proposal.cuisine in proposal.plan
    assert proposal.start_time in proposal.plan
    assert proposal.budget in proposal.plan
    assert proposal.summary == proposal.plan
    assert proposal.spoken_text == f"【解释】{proposal.explanation}\n【方案】{proposal.plan}"
    assert not proposal.spoken_text.startswith(("大家好", "你好", "我是", "先说一下"))


def test_mock_proposal_does_not_guess_missing_executable_details():
    proposal = MockAgentSuite().generate_proposal(
        "今晚聚餐",
        UserProfile(user_id="a", name="小安"),
        [],
        [],
        1,
        3,
    )

    assert proposal.cuisine == "待确认"
    assert proposal.start_time == "待确认"
    assert proposal.budget == "待确认"
    assert "没有已明确的公开选择" in proposal.explanation
    assert "餐饮类型待确认" in proposal.plan
    assert "时间待确认" in proposal.plan
    assert "预算待确认" in proposal.plan
    assert proposal.spoken_text == f"【解释】{proposal.explanation}\n【方案】{proposal.plan}"


def test_mock_proposal_evolves_from_best_public_scoreboard_candidate_across_all_rounds():
    first_round = RoundRecord(
        agent_round=1,
        proposals=[
            Proposal(
                id="r1-b",
                author_user_id="b",
                title="第一轮公开方案",
                cuisine="火锅",
                start_time="18:00",
                budget="60 元以内",
                explanation="第一轮火锅被多人拒绝。",
                plan="18:00吃火锅，人均预算60元。",
                summary="18:00吃火锅，人均预算60元。",
            )
        ],
        scoreboard=[],
    )
    first_round.scoreboard = [
        ProposalScore(
            proposal=first_round.proposals[0],
            agree_count=0,
            acceptable_count=0,
            reject_count=3,
            average_satisfaction=30,
            minimum_satisfaction=10,
            is_consensus=False,
        )
    ]
    second_round = RoundRecord(
        agent_round=2,
        proposals=[
            Proposal(
                id="r2-b",
                author_user_id="b",
                title="第二轮烤肉方案",
                cuisine="烤肉",
                start_time="19:00",
                budget="90 元以内",
                explanation="第二轮烤肉的公开接受度更高。",
                plan="19:00吃烤肉，人均预算90元。",
                summary="19:00吃烤肉，人均预算90元。",
                agent_round=2,
            )
        ],
    )
    second_round.scoreboard = [
        ProposalScore(
            proposal=second_round.proposals[0],
            agree_count=2,
            acceptable_count=1,
            reject_count=0,
            average_satisfaction=88,
            minimum_satisfaction=76,
            is_consensus=True,
        )
    ]

    proposal = MockAgentSuite().generate_proposal(
        "今晚聚餐",
        UserProfile(user_id="a", name="小安"),
        [first_round, second_round],
        [],
        2,
        3,
    )

    assert proposal.cuisine == "烤肉"
    assert proposal.start_time == "19:00"
    assert proposal.budget == "90 元以内"


def test_mock_proposal_uses_domain_ranking_accept_count_before_average_satisfaction():
    more_accepted = Proposal(
        id="r1-more-accepted",
        author_user_id="b",
        title="更多人接受的火锅",
        cuisine="火锅",
        start_time="18:30",
        budget="80 元以内",
        explanation="拒绝数相同，但接受人数更多。",
        plan="18:30吃火锅，人均预算80元。",
        summary="18:30吃火锅，人均预算80元。",
        agent_round=1,
    )
    slightly_higher_average = Proposal(
        id="r2-higher-average",
        author_user_id="c",
        title="平均满意度略高的烤肉",
        cuisine="烤肉",
        start_time="19:30",
        budget="100 元以内",
        explanation="拒绝数相同，平均满意度略高但接受人数更少。",
        plan="19:30吃烤肉，人均预算100元。",
        summary="19:30吃烤肉，人均预算100元。",
        agent_round=2,
    )
    history = [
        RoundRecord(
            agent_round=1,
            proposals=[more_accepted],
            scoreboard=[
                ProposalScore(
                    proposal=more_accepted,
                    agree_count=2,
                    acceptable_count=1,
                    reject_count=0,
                    average_satisfaction=82,
                    minimum_satisfaction=76,
                    is_consensus=True,
                )
            ],
        ),
        RoundRecord(
            agent_round=2,
            proposals=[slightly_higher_average],
            scoreboard=[
                ProposalScore(
                    proposal=slightly_higher_average,
                    agree_count=1,
                    acceptable_count=1,
                    reject_count=0,
                    average_satisfaction=84,
                    minimum_satisfaction=78,
                    is_consensus=False,
                )
            ],
        ),
    ]

    proposal = MockAgentSuite().generate_proposal(
        "今晚聚餐",
        UserProfile(user_id="a", name="小安"),
        history,
        [],
        2,
        3,
    )

    assert proposal.cuisine == "火锅"
    assert proposal.start_time == "18:30"
    assert proposal.budget == "80 元以内"


def test_mock_proposal_uses_public_best_proposal_from_prior_human_cycle():
    prior_proposal = Proposal(
        id="cycle-1-best",
        author_user_id="b",
        title="公开最佳日料方案",
        cuisine="日料",
        start_time="20:00",
        budget="120 元以内",
        explanation="上一真人循环的公开最佳结果。",
        plan="20:00吃日料，人均预算120元。",
        summary="20:00吃日料，人均预算120元。",
    )
    prior = PublicPriorResult(
        human_cycle=1,
        agent_round=2,
        source="agent_history_best",
        best_proposal=prior_proposal,
        best_proposer_user_id="b",
    )

    proposal = MockAgentSuite().generate_proposal(
        "今晚聚餐",
        UserProfile(user_id="a", name="小安"),
        [],
        [prior],
        0,
        1,
    )

    assert proposal.cuisine == "日料"
    assert proposal.start_time == "20:00"
    assert proposal.budget == "120 元以内"


def test_mock_proposal_uses_rejection_feedback_from_intent_summary():
    profile = apply_feedback(UserProfile(user_id="a", name="小安"), "不要火锅")
    prior_hotpot = Proposal(
        id="prior-hotpot",
        author_user_id="b",
        title="火锅",
        cuisine="火锅",
        start_time="19:00",
        budget="80 元以内",
        explanation="此前公开方案。",
        plan="19:00吃火锅，人均预算80元。",
        summary="19:00吃火锅，人均预算80元。",
    )
    prior = PublicPriorResult(
        human_cycle=1,
        agent_round=1,
        source="agent_consensus",
        best_proposal=prior_hotpot,
        best_proposer_user_id="b",
    )

    proposal = MockAgentSuite().generate_proposal("今晚聚餐", profile, [], [prior], 0, 1)

    assert proposal.cuisine != "火锅"


def test_mock_proposal_ids_are_unique_across_human_cycles():
    suite = MockAgentSuite()
    profile = UserProfile(user_id="a", name="小安", public_preferences=["19:00吃火锅"])

    first = suite.generate_proposal("今晚聚餐", profile, [], [], 0, 1)
    second = suite.generate_proposal("今晚聚餐", profile, [], [], 0, 1)

    assert first.id != second.id


def test_proposal_agent_signature_has_no_long_term_memory_input():
    assert "memory_text" not in inspect.signature(ProposalAgent.generate).parameters
    assert "personal_memory" not in inspect.signature(ProposalAgent.generate).parameters


@pytest.mark.parametrize(
    ("preference", "expected_time", "expected_budget"),
    [
        ("25:99 吃火锅", "待确认", "待确认"),
        ("19:00 吃火锅，预算1000元", "19:00", "1000 元以内"),
    ],
)
def test_mock_proposal_validates_time_and_preserves_full_budget(preference, expected_time, expected_budget):
    proposal = MockAgentSuite().generate_proposal(
        "今晚聚餐",
        UserProfile(user_id="a", name="小安", public_preferences=[preference]),
        [],
        [],
        1,
        1,
    )

    assert proposal.start_time == expected_time
    assert proposal.budget == expected_budget
    if expected_time == "待确认":
        assert "时间待确认" in proposal.plan
        assert "25:99" not in proposal.plan
    else:
        assert expected_time in proposal.plan
    if expected_budget != "待确认":
        assert expected_budget in proposal.plan


def test_evaluation_agent_scores_all_proposals_in_one_model_call():
    model = FakeStructuredModel()
    profile = UserProfile(user_id="a", name="小安")
    proposals = [
        Proposal(id="p1", author_user_id="a", title="A", explanation="理由A", plan="A", summary="A"),
        Proposal(id="p2", author_user_id="b", title="B", explanation="理由B", plan="B", summary="B"),
    ]

    results = EvaluationAgent(model).evaluate("今晚聚餐", profile, proposals)

    assert {item.proposal_id for item in results} == {"p1", "p2"}
    assert all(item.agent_id == "a" for item in results)
    assert len(model.calls) == 1


def test_evaluation_input_only_contains_own_profile_goal_and_proposals():
    model = FakeStructuredModel()
    profile = UserProfile(user_id="a", name="小安", intent_summary="争取七点以后开餐")
    proposals = [
        Proposal(id="p1", author_user_id="b", title="A", explanation="理由A", plan="A", summary="A")
    ]

    EvaluationAgent(model).evaluate("今晚聚餐", profile, proposals)

    payload = __import__("json").loads(model.calls[0][2])
    assert set(payload) == {"scenario", "own_profile", "own_goal", "proposals"}
    assert payload["own_goal"] == "争取七点以后开餐"


def test_dorm_profile_prompt_and_payload_are_scenario_specific():
    model = FakeStructuredModel()

    ProfileAgent(model).generate(
        ParticipantInput(user_id="a", name="小安", input_text="23:00 后保持安静"),
        "制定宿舍公约",
        scenario="dorm",
    )

    _, system_prompt, user_prompt = model.calls[0]
    assert "作息" in system_prompt
    assert "卫生" in system_prompt
    assert "隐私底线" in system_prompt
    assert __import__("json").loads(user_prompt)["scenario"] == "dorm"


def test_dorm_proposal_prompt_generates_generic_rule_details():
    model = DormProposalModel()
    profile = UserProfile(user_id="a", name="小安", explicit_proposal="23:00 后保持安静")

    proposal = ProposalAgent(model).generate(
        "制定宿舍公约：确定作息和卫生规则",
        profile,
        [],
        [],
        1,
        1,
        scenario="dorm",
    )

    _, system_prompt, user_prompt = model.calls[0]
    assert "宿舍公约" in system_prompt
    assert "逐项回答" in system_prompt
    assert __import__("json").loads(user_prompt)["scenario"] == "dorm"
    assert proposal.details == {"安静时段": "23:00-07:00", "卫生值日": "每周轮换"}
    assert proposal.cuisine == ""


def test_dorm_mock_suite_generates_executable_dorm_rules():
    suite = MockAgentSuite()
    profile = suite.generate_profile(
        ParticipantInput(
            user_id="a",
            name="小安",
            input_text="希望 23:00 后保持安静，卫生每周轮换一次",
        ),
        "制定宿舍公约：确定作息和卫生规则",
        scenario="dorm",
    )

    proposal = suite.generate_proposal(
        "制定宿舍公约：确定作息和卫生规则",
        profile,
        [],
        [],
        1,
        1,
        scenario="dorm",
    )

    assert profile.explicit_proposal
    assert proposal.details["安静时段"] == "23:00 后"
    assert proposal.details["卫生值日"] == "每周轮换一次"
    assert "安静" in proposal.plan
    assert "卫生" in proposal.plan


def test_dorm_evaluation_prompt_uses_dorm_boundaries():
    model = FakeStructuredModel()
    proposals = [
        Proposal(id="p1", author_user_id="a", title="公约一", explanation="安排安静时段。", plan="23:00 后保持安静。", summary="ignored"),
        Proposal(id="p2", author_user_id="b", title="公约二", explanation="安排卫生轮换。", plan="每周轮换卫生值日。", summary="ignored"),
    ]

    EvaluationAgent(model).evaluate(
        "制定宿舍公约",
        UserProfile(user_id="a", intent_summary="希望晚上安静"),
        proposals,
        scenario="dorm",
    )

    _, system_prompt, user_prompt = model.calls[0]
    assert "宿舍公约" in system_prompt
    assert "生活边界" in system_prompt
    assert __import__("json").loads(user_prompt)["scenario"] == "dorm"


@pytest.mark.parametrize(
    ("scenario", "topic", "input_text", "expected_keys"),
    [
        (
            "elevator",
            "老旧小区加装电梯：确定建设方案、费用分摊、低层补偿和后续维保",
            "住在六楼，支持加装，建设费用最多承担四万元",
            {"建设方案", "费用分摊", "低层补偿", "运行维保"},
        ),
        (
            "shift",
            "下月排班：确保岗位覆盖，并确定夜班、周末班和临时换班规则",
            "每月最多两个夜班，周末至少保留一天休息",
            {"岗位覆盖", "夜班分配", "周末排班", "换班机制"},
        ),
        (
            "care",
            "下月照护计划：确定陪护时间、费用分担、就医与紧急响应责任",
            "可以承担部分费用，每月周末回去两次",
            {"日常陪护", "费用分担", "就医责任", "紧急响应"},
        ),
    ],
)
def test_high_conflict_mock_scenes_generate_complete_domain_proposals(
    scenario, topic, input_text, expected_keys
):
    suite = MockAgentSuite()
    profile = suite.generate_profile(
        ParticipantInput(user_id="a", name="甲方", input_text=input_text),
        topic,
        scenario=scenario,
    )

    proposal = suite.generate_proposal(topic, profile, [], [], 0, 1, scenario=scenario)

    assert profile.explicit_proposal
    assert set(proposal.details) == expected_keys
    assert all(value and "待协商" not in value for value in proposal.details.values())
    assert all(key in proposal.plan for key in expected_keys)
