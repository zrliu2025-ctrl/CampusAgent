import pytest

from app.domain.scenarios import SCENARIOS, get_scenario


def test_scenario_registry_exposes_all_five_consensus_products():
    assert set(SCENARIOS) == {"dinner", "dorm", "elevator", "shift", "care"}

    dorm = get_scenario("dorm")

    assert dorm.product_name == "寝约"
    assert dorm.default_topic == "制定宿舍公约：确定作息、卫生和公共空间规则"
    assert {"作息", "卫生", "噪音", "访客", "费用"}.issubset(dorm.focus_dimensions)
    assert "隐私" in dorm.profile_guidance
    assert "宿舍公约" in dorm.proposal_guidance

    assert get_scenario("elevator").product_name == "梯议"
    assert "费用分摊" in get_scenario("elevator").default_topic
    assert "低层补偿" in get_scenario("elevator").proposal_guidance

    assert get_scenario("shift").product_name == "班衡"
    assert "岗位覆盖" in get_scenario("shift").default_topic
    assert "夜班" in get_scenario("shift").proposal_guidance

    assert get_scenario("care").product_name == "安护"
    assert "照护" in get_scenario("care").default_topic
    assert "紧急响应" in get_scenario("care").proposal_guidance


def test_dorm_proposal_guidance_limits_scope_and_requires_structured_details():
    guidance = get_scenario("dorm").proposal_guidance

    assert "只处理 topic" in guidance
    assert "不得主动扩展" in guidance
    assert "details" in guidance
    assert "每个主题事项" in guidance


def test_unknown_scenario_is_rejected():
    with pytest.raises(ValueError, match="未知共识场景"):
        get_scenario("unknown")
