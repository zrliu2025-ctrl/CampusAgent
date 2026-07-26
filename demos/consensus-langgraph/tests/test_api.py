from fastapi.testclient import TestClient
import json
import pytest

from app.api import create_app
from app.graph import service as service_module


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

LEGACY_PROFILE_FIELDS = {
    "private_context",
    "concession_ladder",
    "disclosure_rules",
    "inferred_items",
    "tolerance",
    "concessions",
}


def make_client(tmp_path):
    return TestClient(create_app(tmp_path))


def test_checkpoint_serializer_uses_exact_current_schema_types(tmp_path, monkeypatch):
    captured = {}
    serializer_type = service_module.JsonPlusSerializer

    def capture_serializer(*args, **kwargs):
        captured.update(kwargs)
        return serializer_type(*args, **kwargs)

    monkeypatch.setattr(service_module, "JsonPlusSerializer", capture_serializer)

    make_client(tmp_path)

    schema_types = {
        "ParticipantInput",
        "UserProfile",
        "Proposal",
        "Evaluation",
        "ProposalScore",
        "RoundRecord",
        "NegotiationResult",
        "HumanDecision",
        "HumanCycleRecord",
        "FinalResult",
    }
    assert set(captured["allowed_msgpack_modules"]) == {
        ("app.domain.schemas", name) for name in schema_types
    }


def test_health_and_model_profiles_hide_keys(tmp_path):
    client = make_client(tmp_path)

    assert client.get("/health").json()["status"] == "ok"
    profiles = client.get("/api/model-profiles").json()
    assert "api_key" not in str(profiles).lower()


def test_root_serves_thin_backend_console(tmp_path):
    response = make_client(tmp_path).get("/")

    assert response.status_code == 200
    assert "同频点" in response.text


def test_console_and_static_assets_disable_browser_cache(tmp_path):
    client = make_client(tmp_path)

    root = client.get("/")
    redirect = client.get("/", follow_redirects=False)
    console = client.get("/console")
    script = client.get("/static/app.js")

    assert redirect.status_code in {302, 307}
    assert redirect.headers["location"] == "/console"
    assert "no-store" in root.headers["cache-control"]
    assert "no-store" in console.headers["cache-control"]
    assert "no-store" in script.headers["cache-control"]


def test_session_creation_stream_reports_each_profile_before_final_state(tmp_path):
    client = make_client(tmp_path)

    with client.stream(
        "POST",
        "/api/sessions/stream",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅"},
                {"user_id": "b", "name": "小白", "input_text": "七点以后更合适"},
                {"user_id": "c", "name": "小陈", "input_text": "都可以"},
            ],
        },
    ) as response:
        events = [
            json.loads(line.removeprefix("data: "))
            for line in response.iter_lines()
            if line.startswith("data: ")
        ]

    assert response.status_code == 200
    assert events[0]["type"] == "session_started"
    assert events[0]["session_id"].startswith("mock-")
    started = [item for item in events if item["type"] == "profile_started"]
    completed = [item for item in events if item["type"] == "profile_completed"]
    assert {item["user_id"] for item in started} == {"a", "b", "c"}
    assert {item["profile"]["user_id"] for item in completed} == {"a", "b", "c"}
    assert [item["completed"] for item in completed] == [1, 2, 3]
    assert all(item["total"] == 3 for item in completed)
    assert all("input_text" not in json.dumps(item, ensure_ascii=False) for item in events)
    assert events[-1]["type"] == "state"
    assert events[-1]["state"]["pending_action"] == "profile_confirmation"


@pytest.mark.parametrize(
    ("method", "kwargs"),
    [
        ("get", {}),
        ("put", {"json": {"memory_text": "喜欢日料"}}),
        ("delete", {}),
    ],
)
def test_long_term_memory_api_is_not_exposed(tmp_path, method, kwargs):
    client = make_client(tmp_path)

    assert getattr(client, method)("/api/memories/u1", **kwargs).status_code == 404


def test_backend_only_mock_flow_activates_silent_rejector_in_next_human_cycle(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "max_agent_rounds": 2,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅"},
                {"user_id": "b", "name": "小白", "input_text": "六点太早"},
                {"user_id": "c", "name": "小陈", "input_text": "都可以"},
            ],
        },
    )
    assert created.status_code == 200
    first = created.json()
    session_id = first["session_id"]
    assert first["pending_action"] == "profile_confirmation"
    assert first["profiles"]["c"]["participation_mode"] == "silent_accept"
    assert all(set(profile) == PROFILE_FIELDS for profile in first["profiles"].values())

    negotiated = client.post(
        f"/api/sessions/{session_id}/profiles/confirm",
        json={"profiles": list(first["profiles"].values())},
    ).json()
    first_authors = {
        item["author_user_id"]
        for item in negotiated["current_result"]["history"][0]["proposals"]
    }
    assert first_authors == {"a", "b"}
    assert negotiated["human_cycle"] == 1
    assert negotiated["pending_action"] == "human_confirmation"

    second = client.post(
        f"/api/sessions/{session_id}/confirm",
        json={
            "decisions": [
                {"user_id": "a", "decision": "accept"},
                {"user_id": "b", "decision": "accept"},
                {"user_id": "c", "decision": "reject", "feedback": "其实我不想吃火锅"},
            ]
        },
    ).json()
    assert second["human_cycle"] == 2
    assert second["pending_action"] == "profile_reconfirmation"
    assert second["profiles"]["c"]["participation_mode"] == "active"
    assert "其实我不想吃火锅" in second["profiles"]["c"]["intent_summary"]

    renegotiated = client.post(
        f"/api/sessions/{session_id}/profiles/confirm",
        json={"profiles": list(second["profiles"].values())},
    ).json()
    second_authors = {
        item["author_user_id"]
        for item in renegotiated["current_result"]["history"][0]["proposals"]
    }
    assert renegotiated["pending_action"] == "human_confirmation"
    assert second_authors == {"a", "b", "c"}


def test_profile_confirmation_requires_at_least_one_explicit_initial_proposal(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "都可以"},
                {"user_id": "b", "name": "小白", "input_text": "预算别太高"},
            ],
        },
    ).json()

    response = client.post(
        f"/api/sessions/{created['session_id']}/profiles/confirm",
        json={"profiles": list(created["profiles"].values())},
    )

    assert response.status_code == 422
    assert "明确初始方案" in response.json()["detail"]


def test_profile_confirmation_rejects_changed_user_identity(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅"},
                {"user_id": "b", "name": "小白", "input_text": "都可以"},
            ],
        },
    ).json()
    profiles = list(created["profiles"].values())
    profiles[1]["user_id"] = "other"

    response = client.post(
        f"/api/sessions/{created['session_id']}/profiles/confirm",
        json={"profiles": profiles},
    )

    assert response.status_code == 422
    assert "身份集合" in response.json()["detail"]


def test_human_rejection_requires_feedback_before_profile_revision(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅"},
                {"user_id": "b", "name": "小白", "input_text": "七点以后"},
            ],
        },
    ).json()
    client.post(
        f"/api/sessions/{created['session_id']}/profiles/confirm",
        json={"profiles": list(created["profiles"].values())},
    )

    response = client.post(
        f"/api/sessions/{created['session_id']}/confirm",
        json={"decisions": [
            {"user_id": "a", "decision": "reject", "feedback": "  "},
            {"user_id": "b", "decision": "accept"},
        ]},
    )

    assert response.status_code == 422
    assert "补充" in response.text


def test_profile_confirmation_stream_emits_tokens_completed_round_and_state(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅"},
                {"user_id": "b", "name": "小白", "input_text": "七点以后更合适"},
            ],
        },
    ).json()

    with client.stream(
        "POST",
        f"/api/sessions/{created['session_id']}/profiles/confirm/stream",
        json={"profiles": list(created["profiles"].values())},
    ) as response:
        events = [
            json.loads(line.removeprefix("data: "))
            for line in response.iter_lines()
            if line.startswith("data: ")
        ]

    assert response.headers["content-type"].startswith("text/event-stream")
    assert any(item["type"] == "proposal_delta" for item in events)
    assert any(item["type"] == "round_completed" for item in events)
    assert any(item["type"] == "human_confirmation_required" for item in events)
    assert events[-1]["type"] == "state"
    assert events[-1]["state"]["pending_action"] == "human_confirmation"


def test_rejection_stream_reports_progressive_profile_revision_without_feedback(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅"},
                {"user_id": "b", "name": "小白", "input_text": "七点以后"},
                {"user_id": "c", "name": "小陈", "input_text": "都可以"},
            ],
        },
    ).json()
    session_id = created["session_id"]
    client.post(
        f"/api/sessions/{session_id}/profiles/confirm",
        json={"profiles": list(created["profiles"].values())},
    )

    with client.stream(
        "POST",
        f"/api/sessions/{session_id}/confirm/stream",
        json={
            "decisions": [
                {"user_id": "a", "decision": "accept"},
                {"user_id": "b", "decision": "reject", "feedback": "七点以后再开始"},
                {"user_id": "c", "decision": "reject", "feedback": "不想吃火锅"},
            ]
        },
    ) as response:
        events = [
            json.loads(line.removeprefix("data: "))
            for line in response.iter_lines()
            if line.startswith("data: ")
        ]

    started = [item for item in events if item["type"] == "profile_revision_started"]
    completed = [item for item in events if item["type"] == "profile_revision_completed"]
    assert {item["user_id"] for item in started} == {"b", "c"}
    assert all(item["total"] == 2 for item in started)
    assert [item["completed"] for item in completed] == [1, 2]
    assert all(item["total"] == 2 for item in completed)
    assert all("feedback" not in json.dumps(item, ensure_ascii=False) for item in started + completed)
    assert events[-1]["state"]["pending_action"] == "profile_reconfirmation"


def test_session_responses_omit_memory_input_and_all_legacy_profile_fields(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅"},
                {"user_id": "b", "name": "小白", "input_text": "七点以后"},
            ],
        },
    ).json()
    profiles = list(created["profiles"].values())

    confirmed = client.post(
        f"/api/sessions/{created['session_id']}/profiles/confirm",
        json={"profiles": profiles},
    ).json()

    assert "memories" not in confirmed
    assert all("input_text" not in item for item in confirmed["participants"])
    for response in (created, confirmed):
        for profile in response["profiles"].values():
            assert LEGACY_PROFILE_FIELDS.isdisjoint(profile)


def test_same_user_id_in_independent_sessions_does_not_inherit_preferences_or_results(tmp_path):
    client = make_client(tmp_path)
    first = client.post(
        "/api/sessions",
        json={
            "topic": "第一次聚餐",
            "mock_mode": True,
            "max_agent_rounds": 1,
            "max_human_cycles": 1,
            "participants": [
                {"user_id": "same-user", "name": "小安", "input_text": "18:00 吃火锅，人均 80 元以内"},
                {"user_id": "first-peer", "name": "小白", "input_text": "都可以"},
            ],
        },
    ).json()
    first_negotiated = client.post(
        f"/api/sessions/{first['session_id']}/profiles/confirm",
        json={"profiles": list(first["profiles"].values())},
    ).json()
    client.post(
        f"/api/sessions/{first['session_id']}/confirm",
        json={"decisions": [
            {"user_id": "same-user", "decision": "accept"},
            {"user_id": "first-peer", "decision": "accept"},
        ]},
    )
    assert "火锅" in first_negotiated["current_result"]["proposal"]["plan"]

    second = client.post(
        "/api/sessions",
        json={
            "topic": "第二次聚餐",
            "mock_mode": True,
            "max_agent_rounds": 1,
            "participants": [
                {"user_id": "same-user", "name": "小安", "input_text": "预算可以商量"},
                {"user_id": "second-peer", "name": "小陈", "input_text": "19:00 吃简餐，人均 60 元以内"},
            ],
        },
    ).json()
    second_negotiated = client.post(
        f"/api/sessions/{second['session_id']}/profiles/confirm",
        json={"profiles": list(second["profiles"].values())},
    ).json()

    serialized = json.dumps(second_negotiated, ensure_ascii=False)
    assert "第一次聚餐" not in serialized
    assert "18:00" not in serialized
    assert "火锅" not in serialized
    assert "19:00" in serialized
    assert "简餐" in serialized


@pytest.mark.parametrize("use_stream", [False, True])
def test_decision_responses_and_follow_up_session_hide_raw_feedback(tmp_path, use_stream):
    private_feedback = "只提交给系统的真实拒绝理由：家庭安排冲突"
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "topic": "今晚聚餐",
            "mock_mode": True,
            "max_human_cycles": 1,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "18:00 吃火锅"},
                {"user_id": "b", "name": "小白", "input_text": "七点以后"},
            ],
        },
    ).json()
    session_id = created["session_id"]
    client.post(
        f"/api/sessions/{session_id}/profiles/confirm",
        json={"profiles": list(created["profiles"].values())},
    )
    decisions = {
        "decisions": [
            {"user_id": "a", "decision": "reject", "feedback": private_feedback},
            {"user_id": "b", "decision": "accept"},
        ]
    }

    if use_stream:
        with client.stream(
            "POST",
            f"/api/sessions/{session_id}/confirm/stream",
            json=decisions,
        ) as response:
            events = [
                json.loads(line.removeprefix("data: "))
                for line in response.iter_lines()
                if line.startswith("data: ")
            ]
        state_response = events[-1]["state"]
    else:
        state_response = client.post(
            f"/api/sessions/{session_id}/confirm",
            json=decisions,
        ).json()

    follow_up = client.get(f"/api/sessions/{session_id}").json()
    for payload in (state_response, follow_up):
        serialized = json.dumps(payload, ensure_ascii=False)
        assert private_feedback not in serialized
        assert payload["human_history"][0]["decisions"][0]["feedback"] == ""


def test_dorm_scenario_runs_on_shared_graph_and_returns_dorm_rules(tmp_path):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "scenario": "dorm",
            "topic": "制定宿舍公约：确定作息、卫生和公共空间规则",
            "mock_mode": True,
            "participants": [
                {"user_id": "a", "name": "小安", "input_text": "希望 23:00 后保持安静，卫生每周轮换一次"},
                {"user_id": "b", "name": "小白", "input_text": "值日时间可以商量"},
                {"user_id": "c", "name": "小陈", "input_text": "都可以"},
            ],
        },
    ).json()

    assert created["scenario"] == "dorm"
    assert created["pending_action"] == "profile_confirmation"
    assert created["profiles"]["a"]["explicit_proposal"]

    negotiated = client.post(
        f"/api/sessions/{created['session_id']}/profiles/confirm",
        json={"profiles": list(created["profiles"].values())},
    ).json()

    assert negotiated["scenario"] == "dorm"
    assert negotiated["pending_action"] == "human_confirmation"
    proposal = negotiated["current_result"]["proposal"]
    assert proposal["details"]["安静时段"] == "23:00 后"
    assert proposal["details"]["卫生值日"] == "每周轮换一次"
    assert "公共空间" in proposal["details"]
    assert proposal["cuisine"] == ""


@pytest.mark.parametrize(
    ("scenario", "topic", "inputs", "expected_keys"),
    [
        (
            "elevator",
            "老旧小区加装电梯：确定建设方案、费用分摊、低层补偿和后续维保",
            ["住在六楼，支持加装，最多承担 4 万元", "住在一楼，需要采光评估和合理补偿", "住在三楼，支持按楼层分摊"],
            {"建设方案", "费用分摊", "低层补偿", "运行维保"},
        ),
        (
            "shift",
            "下月排班：确保岗位覆盖，并确定夜班、周末班和临时换班规则",
            ["每月最多 2 个夜班", "周末至少休息一天，可以换班", "连续工作不能超过 5 天"],
            {"岗位覆盖", "夜班分配", "周末排班", "换班机制"},
        ),
        (
            "care",
            "下月照护计划：确定陪护时间、费用分担、就医与紧急响应责任",
            ["周末可以陪护并承担 40% 费用", "可以负责平日就医", "可以承担采购和日常探视"],
            {"日常陪护", "费用分担", "就医责任", "紧急响应"},
        ),
    ],
)
def test_high_conflict_scenarios_run_end_to_end_on_shared_graph(
    tmp_path, scenario, topic, inputs, expected_keys
):
    client = make_client(tmp_path)
    created = client.post(
        "/api/sessions",
        json={
            "scenario": scenario,
            "topic": topic,
            "mock_mode": True,
            "participants": [
                {"user_id": chr(97 + index), "name": f"参与者{index + 1}", "input_text": text}
                for index, text in enumerate(inputs)
            ],
        },
    ).json()

    negotiated = client.post(
        f"/api/sessions/{created['session_id']}/profiles/confirm",
        json={"profiles": list(created["profiles"].values())},
    ).json()

    assert negotiated["scenario"] == scenario
    assert negotiated["pending_action"] == "human_confirmation"
    assert set(negotiated["current_result"]["proposal"]["details"]) == expected_keys
