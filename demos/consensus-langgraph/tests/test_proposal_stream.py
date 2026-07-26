import json

import pytest

from app.agents.proposal_stream import ProposalStreamParser, StreamingProposalAgent
from app.domain.schemas import Proposal, PublicPriorResult, RoundRecord, UserProfile


class Chunk:
    def __init__(self, content):
        self.content = content


def stream_text(metadata, speech, chunk_sizes=None):
    text = f"{json.dumps(metadata, ensure_ascii=False)}\n---SPEECH---\n{speech}"
    if not chunk_sizes:
        return [text]
    chunks = []
    offset = 0
    for size in chunk_sizes:
        chunks.append(text[offset:offset + size])
        offset += size
    chunks.append(text[offset:])
    return chunks


class StreamingModel:
    def __init__(self, chunks):
        self.chunks = chunks
        self.messages = None

    def stream(self, messages):
        self.messages = messages
        for chunk in self.chunks:
            yield Chunk(chunk)


def metadata(**updates):
    values = {
        "title": "七点火锅",
        "cuisine": "火锅",
        "start_time": "19:00",
        "budget": "80元",
        "conditions": [],
        "explanation": "时间与预算存在分歧，先采用都能接受的交集。",
        "plan": "19:00吃火锅，人均预算80元。",
    }
    values.update(updates)
    return values


def test_parser_hides_metadata_and_emits_exact_labeled_public_speech():
    parser = ProposalStreamParser()
    speech = "【解释】时间与预算存在分歧，先采用都能接受的交集。\n【方案】19:00吃火锅，人均预算80元。"
    raw = json.dumps(metadata(), ensure_ascii=False)

    assert parser.feed(raw[:35]) == []
    emitted = parser.feed(raw[35:] + "\n---SPEECH---\n【解释】时间与预算存在分歧，")
    emitted += parser.feed("先采用都能接受的交集。\n【方案】19:00吃火锅，人均预算80元。")

    proposal = parser.finish(user_id="a", agent_round=2)

    assert "title" not in "".join(emitted)
    assert "cuisine" not in "".join(emitted)
    assert "".join(emitted) == speech
    assert proposal.explanation == metadata()["explanation"]
    assert proposal.plan == metadata()["plan"]
    assert proposal.summary == proposal.plan
    assert proposal.spoken_text == speech
    assert proposal.author_user_id == "a"
    assert proposal.agent_round == 2


def test_parser_supports_delimiter_and_labels_split_across_chunks():
    parser = ProposalStreamParser()
    raw = json.dumps(metadata(cuisine="简餐", plan="19:00吃简餐，人均预算80元。"), ensure_ascii=False)

    assert parser.feed(raw + "\n---SPE") == []
    emitted = parser.feed("ECH---\n【解")
    emitted += parser.feed("释】时间与预算存在分歧，先采用都能接受的交集。\n【方")
    emitted += parser.feed("案】19:00吃简餐，人均预算80元。")

    proposal = parser.finish(user_id="a", agent_round=1)
    assert "".join(emitted) == proposal.spoken_text
    assert proposal.plan == "19:00吃简餐，人均预算80元。"


def test_parser_does_not_emit_trailing_transport_whitespace():
    parser = ProposalStreamParser()
    speech = "【解释】时间与预算存在分歧，先采用都能接受的交集。\n【方案】19:00吃火锅，人均预算80元。"

    emitted = parser.feed("".join(stream_text(metadata(), speech + "\n  ")))
    proposal = parser.finish(user_id="a", agent_round=1)

    assert "".join(emitted) == speech
    assert proposal.spoken_text == speech


def test_parser_normalizes_common_model_metadata_variants():
    parser = ProposalStreamParser()
    parser.feed(
        json.dumps(
            metadata(
                budget=80,
                conditions="排除日料，开始时间不早于19:00",
                plan="19:00吃火锅，人均预算80。",
            ),
            ensure_ascii=False,
        )
        + "\n---SPEECH---\n"
        + "【解释】时间与预算存在分歧，先采用都能接受的交集。\n【方案】19:00吃火锅，人均预算80。"
    )

    proposal = parser.finish(user_id="b", agent_round=1)

    assert proposal.budget == "80"
    assert proposal.conditions == ["排除日料，开始时间不早于19:00"]


def test_parser_normalizes_string_details_from_openai_compatible_models():
    parser = ProposalStreamParser()
    values = metadata(
        details="岗位覆盖：每班至少两人；夜班分配：优先自愿报名",
        explanation="先保证岗位覆盖，再平衡夜班负担。",
        plan="每班至少两人，夜班优先自愿报名。",
    )
    speech = f"【解释】{values['explanation']}\n【方案】{values['plan']}"
    parser.feed("".join(stream_text(values, speech)))

    proposal = parser.finish(user_id="a", agent_round=1, scenario="shift")

    assert proposal.details == {"方案要点": values["details"]}


def test_parser_accepts_executable_plan_with_more_specific_metadata_wording():
    parser = ProposalStreamParser()
    values = metadata(
        cuisine="火锅（优先鸳鸯锅）",
        budget="人均不超过80元",
        plan="19:00去吃火锅，人均预算控制在80元以内。",
    )
    speech = f"【解释】{values['explanation']}\n【方案】{values['plan']}"
    parser.feed("".join(stream_text(values, speech)))

    proposal = parser.finish(user_id="a", agent_round=1)

    assert proposal.cuisine == "火锅（优先鸳鸯锅）"
    assert proposal.plan == "19:00去吃火锅，人均预算控制在80元以内。"


@pytest.mark.parametrize(
    ("raw", "error"),
    [
        ("---SPEECH---\n【解释】理由\n【方案】19:00吃火锅，人均预算80元。", "元数据"),
        (json.dumps(metadata(), ensure_ascii=False), "分隔符"),
    ],
)
def test_parser_rejects_stream_without_complete_metadata_or_delimiter(raw, error):
    parser = ProposalStreamParser()
    parser.feed(raw)

    with pytest.raises(ValueError, match=error):
        parser.finish(user_id="a", agent_round=1)


@pytest.mark.parametrize("field", ["explanation", "plan"])
def test_parser_rejects_empty_required_metadata_fields(field):
    parser = ProposalStreamParser()
    parser.feed("".join(stream_text(metadata(**{field: "  "}), "【解释】理由\n【方案】19:00吃火锅，人均预算80元。")))

    with pytest.raises(ValueError, match="元数据"):
        parser.finish(user_id="a", agent_round=1)


@pytest.mark.parametrize(
    ("speech", "error"),
    [
        ("理由\n【方案】19:00吃火锅，人均预算80元。", "标签"),
        ("【解释】理由\n19:00吃火锅，人均预算80元。", "标签"),
        ("【解释】\n【方案】19:00吃火锅，人均预算80元。", "解释"),
        ("【解释】理由\n【方案】", "方案"),
        ("大家好，【解释】理由\n【方案】19:00吃火锅，人均预算80元。", "标签|问候"),
        ("【解释】你好，预算需要折中。\n【方案】19:00吃火锅，人均预算80元。", "问候|自我介绍"),
        ("【解释】我是小安，预算需要折中。\n【方案】19:00吃火锅，人均预算80元。", "问候|自我介绍"),
        ("【解释】先说一下，预算需要折中。\n【方案】19:00吃火锅，人均预算80元。", "问候|自我介绍"),
        ("【解释】预算需要折中。\n【方案】19:00吃火锅，大家好，人均预算80元。", "问候|自我介绍"),
        ("【解释】用户画像显示预算需要折中。\n【方案】19:00吃火锅，人均预算80元。", "报告腔"),
        ("【解释】预算需要折中。\n【方案】19:00吃火锅，人均预算80元，分析如下。", "报告腔"),
    ],
)
def test_parser_rejects_missing_labels_empty_sections_and_greetings(speech, error):
    parser = ProposalStreamParser()
    values = metadata()
    if speech.startswith("【解释】") and "\n【方案】" in speech:
        explanation, plan = speech.removeprefix("【解释】").split("\n【方案】", 1)
        if explanation and plan:
            values.update(explanation=explanation, plan=plan)
    parser.feed("".join(stream_text(values, speech)))

    with pytest.raises(ValueError, match=error):
        parser.finish(user_id="a", agent_round=1)


@pytest.mark.parametrize(
    ("field", "value", "plan", "expected_clause"),
    [
        ("cuisine", "火锅", "19:00聚餐，人均预算80元。", "餐饮类型：火锅"),
        ("start_time", "19:00", "吃火锅，人均预算80元。", "时间：19:00"),
        ("budget", "80元", "19:00吃火锅。", "预算：80元"),
    ],
)
def test_parser_completes_plan_from_structured_metadata(field, value, plan, expected_clause):
    parser = ProposalStreamParser()
    values = metadata(plan=plan)
    assert values[field] == value
    speech = f"【解释】时间与预算存在分歧，先采用都能接受的交集。\n【方案】{plan}"
    parser.feed("".join(stream_text(values, speech)))

    proposal = parser.finish(user_id="a", agent_round=1)

    assert expected_clause in proposal.plan
    assert expected_clause in proposal.spoken_text


def test_parser_accepts_explicit_pending_confirmation_values():
    parser = ProposalStreamParser()
    values = metadata(
        cuisine="待确认",
        start_time="待确认",
        budget="待确认",
        explanation="目前没有足够的公开信息确定细节。",
        plan="餐饮类型待确认；时间待确认；预算待确认，由参与者确认后执行。",
    )
    parser.feed(
        "".join(
            stream_text(
                values,
                "【解释】目前没有足够的公开信息确定细节。\n【方案】餐饮类型待确认；时间待确认；预算待确认，由参与者确认后执行。",
            )
        )
    )

    proposal = parser.finish(user_id="a", agent_round=1)
    assert proposal.cuisine == proposal.start_time == proposal.budget == "待确认"


def test_parser_accepts_one_generic_pending_confirmation_for_all_dimensions():
    parser = ProposalStreamParser()
    values = metadata(
        cuisine="待确认",
        start_time="待确认",
        budget="待确认",
        explanation="目前没有足够的公开信息确定细节。",
        plan="餐饮类型、时间和预算均待确认，由参与者确认后执行。",
    )
    speech = f"【解释】{values['explanation']}\n【方案】{values['plan']}"
    parser.feed("".join(stream_text(values, speech)))

    proposal = parser.finish(user_id="a", agent_round=1)

    assert proposal.plan == values["plan"]


def test_parser_accepts_natural_time_wording_when_metadata_is_normalized():
    parser = ProposalStreamParser()
    values = metadata(
        start_time="19:00",
        plan="晚上7点吃火锅，人均预算80元。",
    )
    speech = f"【解释】{values['explanation']}\n【方案】{values['plan']}"
    parser.feed("".join(stream_text(values, speech)))

    proposal = parser.finish(user_id="a", agent_round=1)

    assert proposal.start_time == "19:00"
    assert proposal.plan == values["plan"]


def test_streaming_agent_uses_only_current_profile_and_task_history():
    values = metadata()
    speech = f"【解释】{values['explanation']}\n【方案】{values['plan']}"
    raw = "".join(stream_text(values, speech))
    model = StreamingModel([raw[:35], raw[35:73], raw[73:]])
    emitted = []
    profile = UserProfile(
        user_id="a",
        name="小安",
        tolerable_constraints=["可以晚半小时", "可以换餐厅"],
    )
    history = [
        RoundRecord(
            agent_round=1,
            proposals=[
                Proposal(
                    id="r1-b",
                    author_user_id="b",
                    title="六点简餐",
                    explanation="第一轮公开理由。",
                    plan="18:00吃简餐，人均预算70元。",
                    summary="18:00吃简餐，人均预算70元。",
                )
            ],
        ),
        RoundRecord(
            agent_round=2,
            proposals=[
                Proposal(
                    id="r2-a",
                    author_user_id="a",
                    title="七点火锅",
                    explanation="第二轮公开理由。",
                    plan="19:00吃火锅，人均预算80元。",
                    summary="19:00吃火锅，人均预算80元。",
                    agent_round=2,
                )
            ],
        ),
    ]
    prior = PublicPriorResult(
        best_proposal=history[0].proposals[0],
        best_proposer_user_id="b",
        source="agent_consensus",
        agent_round=1,
        human_cycle=1,
        public_evaluation_summary=["上一真人循环公开接受"],
    )

    proposal = StreamingProposalAgent(model).stream(
        "今晚聚餐", profile, history, [prior], 2, 3, emitted.append
    )

    public_stream = "".join(emitted)
    payload = json.loads(model.messages[1].content)
    assert payload["own_profile"] == profile.model_dump()
    assert payload["available_tolerances"] == ["可以晚半小时", "可以换餐厅"]
    assert payload["completed_history"] == [item.model_dump() for item in history]
    assert payload["prior_human_cycles"] == [prior.model_dump()]
    assert payload["agent_round"] == 3
    assert not (
        {"profile", "available_concessions", "previous_round", "concession_level", "personal_memory"}
        & payload.keys()
    )
    assert public_stream == proposal.spoken_text
    assert proposal.summary == proposal.plan


def test_streaming_agent_rejects_public_text_that_schema_would_normalize():
    values = metadata()
    speech = f"【解释】 {values['explanation']}\n【方案】 {values['plan']}"

    with pytest.raises(ValueError, match="规范|一致"):
        StreamingProposalAgent(StreamingModel(stream_text(values, speech))).stream(
            "今晚聚餐",
            UserProfile(user_id="a", name="小安"),
            [],
            [],
            1,
            1,
            lambda chunk: None,
        )


def test_streaming_agent_never_emits_private_hard_constraint_before_validation():
    values = metadata(
        explanation="因为用户有痔疮，不能久坐，所以要尽快吃完。",
        plan="19:00吃火锅，人均预算80元。",
    )
    speech = f"【解释】{values['explanation']}\n【方案】{values['plan']}"
    emitted = []

    with pytest.raises(ValueError, match="隐私"):
        StreamingProposalAgent(StreamingModel(stream_text(values, speech))).stream(
            "今晚聚餐",
            UserProfile(user_id="a", name="小安", hard_constraints=["我有痔疮，不能久坐"]),
            [],
            [],
            1,
            1,
            emitted.append,
        )

    assert emitted == []


def test_parser_accepts_dorm_metadata_without_dinner_fields():
    parser = ProposalStreamParser()
    dorm_metadata = {
        "title": "安静与卫生公约",
        "details": {"安静时段": "23:00-07:00", "卫生值日": "每周轮换"},
        "conditions": [],
        "explanation": "兼顾休息和公共区域维护。",
        "plan": "23:00 后保持安静；卫生值日每周轮换一次。",
    }
    speech = "【解释】兼顾休息和公共区域维护。\n【方案】23:00 后保持安静；卫生值日每周轮换一次。"

    parser.feed(json.dumps(dorm_metadata, ensure_ascii=False) + "---SPEECH---" + speech)
    proposal = parser.finish("a", 1, scenario="dorm")

    assert proposal.details == dorm_metadata["details"]
    assert proposal.cuisine == ""
    assert proposal.plan == dorm_metadata["plan"]
