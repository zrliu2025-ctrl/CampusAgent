import pytest
from pydantic import ValidationError

from app.domain.schemas import CreateSessionRequest, Evaluation, Proposal, UserProfile


def test_real_proposal_requires_both_public_sections_and_normalizes_public_text():
    proposal = Proposal(
        id="p1",
        author_user_id="a",
        title="七点火锅",
        cuisine="火锅",
        start_time="19:00",
        budget="80元",
        explanation="  预算与时间需要折中。  ",
        plan="  19:00吃火锅，人均预算80元。  ",
        summary="模型返回的旧摘要",
        spoken_text="模型返回的旧发言",
    )

    assert proposal.explanation == "预算与时间需要折中。"
    assert proposal.plan == "19:00吃火锅，人均预算80元。"
    assert proposal.summary == proposal.plan
    assert proposal.spoken_text == "【解释】预算与时间需要折中。\n【方案】19:00吃火锅，人均预算80元。"


@pytest.mark.parametrize(
    ("explanation", "plan"),
    [("有理由", ""), ("", "有方案"), ("", "")],
)
def test_proposal_rejects_empty_public_sections(explanation, plan):
    with pytest.raises(ValidationError, match="explanation.*plan"):
        Proposal(
            id="p1",
            author_user_id="a",
            title="不完整方案",
            explanation=explanation,
            plan=plan,
            summary="兼容摘要",
        )


def test_silent_accept_profile_with_explicit_proposal_becomes_active():
    profile = UserProfile(
        user_id="c",
        participation_mode="silent_accept",
        explicit_proposal="18:00 吃火锅",
    )

    assert profile.participation_mode == "active"


def test_evaluation_clamps_satisfaction_to_supported_range():
    high = Evaluation(
        agent_id="a",
        proposal_id="p",
        decision="agree",
        satisfaction=120,
    )
    low = Evaluation(
        agent_id="a",
        proposal_id="p",
        decision="reject",
        satisfaction=-5,
    )

    assert high.satisfaction == 100
    assert low.satisfaction == 0


def test_user_profile_dump_has_only_the_simplified_negotiation_fields():
    expected_fields = {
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
    dumped = UserProfile(user_id="b").model_dump()
    legacy_fields = {
        "private_context",
        "tolerance",
        "concessions",
        "concession_ladder",
        "disclosure_rules",
        "inferred_items",
    }

    assert set(dumped) == expected_fields
    assert legacy_fields.isdisjoint(dumped)


@pytest.mark.parametrize(
    ("agent_round", "expected"),
    [
        (0, []),
        (1, []),
        (2, ["可以晚半小时"]),
        (3, ["可以晚半小时", "可以换餐厅"]),
        (4, ["可以晚半小时", "可以换餐厅"]),
    ],
)
def test_available_tolerances_are_released_by_agent_round(agent_round, expected):
    profile = UserProfile(
        user_id="b",
        tolerable_constraints=["可以晚半小时", "可以换餐厅"],
    )

    assert profile.available_tolerances(agent_round) == expected


def test_available_tolerances_returns_a_copy():
    profile = UserProfile(user_id="b", tolerable_constraints=["可以晚半小时"])

    available = profile.available_tolerances(3)
    available.append("可以换餐厅")

    assert profile.tolerable_constraints == ["可以晚半小时"]


def test_user_profile_list_defaults_are_not_shared():
    first = UserProfile(user_id="a")
    second = UserProfile(user_id="b")

    first.public_preferences.append("想吃火锅")
    first.tolerable_constraints.append("可以晚半小时")
    first.hard_constraints.append("不能吃花生")

    assert second.public_preferences == []
    assert second.tolerable_constraints == []
    assert second.hard_constraints == []


def test_session_rejects_duplicate_user_ids():
    with pytest.raises(ValidationError, match="用户 ID"):
        CreateSessionRequest(
            topic="今晚聚餐",
            participants=[
                {"user_id": "a", "name": "小安", "input_text": "18点吃火锅"},
                {"user_id": "a", "name": "小白", "input_text": "都可以"},
            ],
            mock_mode=True,
        )


def test_session_allows_up_to_100_participants():
    request = CreateSessionRequest(
        topic="百人聚餐",
        participants=[
            {"user_id": f"u{index}", "name": f"用户{index}", "input_text": "都可以"}
            for index in range(100)
        ],
        mock_mode=True,
    )

    assert len(request.participants) == 100


def test_session_rejects_more_than_100_participants():
    with pytest.raises(ValidationError, match="2 到 100"):
        CreateSessionRequest(
            topic="超大规模聚餐",
            participants=[
                {"user_id": f"u{index}", "name": f"用户{index}", "input_text": "都可以"}
                for index in range(101)
            ],
            mock_mode=True,
        )


def test_agent_round_limit_is_hard_capped_at_three():
    with pytest.raises(ValidationError):
        CreateSessionRequest(
            topic="今晚聚餐",
            max_agent_rounds=4,
            participants=[
                {"user_id": "a", "name": "A", "input_text": "六点吃火锅"},
                {"user_id": "b", "name": "B", "input_text": "都可以"},
            ],
        )


def test_session_scenario_defaults_to_dinner_and_accepts_all_configured_scenes():
    participants = [
        {"user_id": "a", "name": "A", "input_text": "23点后保持安静"},
        {"user_id": "b", "name": "B", "input_text": "都可以"},
    ]

    dinner = CreateSessionRequest(topic="今晚聚餐", participants=participants)
    configured = {
        scenario: CreateSessionRequest(scenario=scenario, topic="多人共识", participants=participants)
        for scenario in ("dorm", "elevator", "shift", "care")
    }

    assert dinner.scenario == "dinner"
    assert {item.scenario for item in configured.values()} == {"dorm", "elevator", "shift", "care"}


def test_proposal_supports_generic_scenario_details():
    proposal = Proposal(
        id="dorm-p1",
        author_user_id="a",
        title="安静与值日公约",
        explanation="兼顾休息和公共区域维护。",
        plan="23:00 后保持安静；每周轮换一次卫生值日。",
        summary="兼容摘要",
        details={"安静时段": "23:00-07:00", "卫生值日": "每周轮换"},
    )

    assert proposal.details == {"安静时段": "23:00-07:00", "卫生值日": "每周轮换"}
