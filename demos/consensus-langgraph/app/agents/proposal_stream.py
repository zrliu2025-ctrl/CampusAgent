from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field, field_validator

from app.agents.privacy import assert_private_constraints_absent
from app.agents.proposal_validation import complete_executable_plan, parse_public_speech
from app.agents.structured_model import _extract_json
from app.domain.schemas import Proposal, PublicPriorResult, RoundRecord, UserProfile
from app.domain.scenarios import ScenarioId, get_scenario


SPEECH_DELIMITER = "---SPEECH---"

STREAM_SYSTEM_PROMPT = f"""你是某一位真实用户的权益协商分身，只代表这位用户争取权益。
先输出一行紧凑 JSON，至少包含 title、cuisine、start_time、budget、conditions、details、explanation、plan；非聚餐场景的 cuisine、start_time、budget 可以为空字符串。
然后单独输出分隔符 {SPEECH_DELIMITER}，再严格逐字输出两行：【解释】explanation 的内容，换行后输出【方案】plan 的内容。
explanation 是可公开的决策理由，不是隐藏思维链。
先识别 topic 中要求形成共识的全部问题，explanation 只解释这些问题的取舍，plan 必须逐项回答。
本人画像没有明确偏好时，可以提出可协商候选，但不得把候选描述成用户原本的偏好；不得捏造用户的健康、预算、日程或其他事实。
每个 topic 明确要求的问题都必须给出具体答案，不得用“待确认”或“待协商”代替；不得扩展 topic 未要求的决策项。
own_profile.hard_constraints 是仅供本人 Agent 判断的隐私底线：必须遵守，但不得在 title、conditions、explanation、plan 中引用、转述、暗示或解释其私密原因。
公开发言直接进入理由，不得打招呼、不得自我介绍，不得输出系统分析、画像报告或私密原因。
只能使用当前允许的让步空间，不能突破硬性约束，也不能捏造用户没有提供的事实。"""


class ProposalMetadata(BaseModel):
    title: str
    cuisine: str = ""
    start_time: str = ""
    budget: str = ""
    conditions: list[str] = Field(default_factory=list)
    details: dict[str, str] = Field(default_factory=dict)
    explanation: str
    plan: str

    @field_validator("title", "cuisine", "start_time", "budget", "explanation", "plan", mode="before")
    @classmethod
    def normalize_text(cls, value) -> str:
        return "" if value is None else str(value)

    @field_validator("title", "explanation", "plan")
    @classmethod
    def require_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("元数据字段不能为空")
        return value

    @field_validator("conditions", mode="before")
    @classmethod
    def normalize_conditions(cls, value) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, str):
            return [value]
        if isinstance(value, (list, tuple, set)):
            return [str(item) for item in value if item is not None and str(item).strip()]
        return [str(value)]

    @field_validator("details", mode="before")
    @classmethod
    def normalize_details(cls, value) -> dict[str, str]:
        if value is None or value == "":
            return {}
        if isinstance(value, dict):
            return {
                str(key): str(item)
                for key, item in value.items()
                if item is not None and str(item).strip()
            }
        if isinstance(value, str):
            return {"方案要点": value.strip()} if value.strip() else {}
        return {"方案要点": str(value)}


class ProposalStreamParser:
    def __init__(self) -> None:
        self._pending = ""
        self._metadata_text = ""
        self._spoken_parts: list[str] = []
        self._trailing_speech_whitespace = ""
        self._speech_started = False

    def feed(self, chunk: str) -> list[str]:
        if not chunk:
            return []
        if self._speech_started:
            return self._append_speech(chunk)

        self._pending += chunk
        delimiter_index = self._pending.find(SPEECH_DELIMITER)
        if delimiter_index < 0:
            return []

        self._metadata_text = self._pending[:delimiter_index].strip()
        speech = self._pending[delimiter_index + len(SPEECH_DELIMITER):]
        self._pending = ""
        self._speech_started = True
        return self._append_speech(speech)

    def _append_speech(self, text: str) -> list[str]:
        if not self._spoken_parts and not self._trailing_speech_whitespace:
            text = text.lstrip(" \t\r\n")
        if not text:
            return []
        text = self._trailing_speech_whitespace + text
        trailing_size = len(text) - len(text.rstrip())
        if trailing_size:
            public_text = text[:-trailing_size]
            self._trailing_speech_whitespace = text[-trailing_size:]
        else:
            public_text = text
            self._trailing_speech_whitespace = ""
        if not public_text:
            return []
        self._spoken_parts.append(public_text)
        return [public_text]

    def finish(
        self,
        user_id: str,
        agent_round: int,
        scenario: ScenarioId = "dinner",
    ) -> Proposal:
        if not self._speech_started or not self._metadata_text:
            raise ValueError("提案流缺少完整元数据或发言分隔符")
        try:
            metadata = ProposalMetadata.model_validate_json(_extract_json(self._metadata_text))
        except Exception as error:
            raise ValueError(f"提案流元数据无效: {error}") from error
        spoken_text = "".join(self._spoken_parts).strip()
        if not spoken_text:
            raise ValueError("提案流没有公开发言")
        explanation, plan = parse_public_speech(spoken_text)
        if explanation != metadata.explanation or plan != metadata.plan:
            raise ValueError("公开解释与方案必须和隐藏元数据一致")
        canonical_speech = f"【解释】{explanation}\n【方案】{plan}"
        if spoken_text != canonical_speech:
            raise ValueError("流式公开文本与规范 Proposal 不一致")
        if scenario == "dinner":
            plan = complete_executable_plan(
                metadata.cuisine, metadata.start_time, metadata.budget, plan
            )
        return Proposal(
            id=f"r{agent_round}-{user_id}-{uuid4().hex[:8]}",
            author_user_id=user_id,
            title=metadata.title,
            cuisine=metadata.cuisine,
            start_time=metadata.start_time,
            budget=metadata.budget,
            conditions=metadata.conditions,
            details=metadata.details,
            explanation=explanation,
            plan=plan,
            summary=plan,
            agent_round=agent_round,
        )


class StreamingProposalAgent:
    def __init__(self, model) -> None:
        self.model = model

    def stream(
        self,
        topic: str,
        profile: UserProfile,
        history: list[RoundRecord],
        prior_results: list[PublicPriorResult],
        concession_level: int,
        agent_round: int,
        emit: Callable[[str], None],
        scenario: ScenarioId = "dinner",
    ) -> Proposal:
        scenario_config = get_scenario(scenario)
        payload = {
            "scenario": scenario,
            "topic": topic,
            "own_profile": profile.model_dump(),
            "available_tolerances": profile.available_tolerances(agent_round),
            "completed_history": [item.model_dump() for item in history],
            "prior_human_cycles": [item.model_dump() for item in prior_results],
            "agent_round": agent_round,
        }
        messages = [
            SystemMessage(content=f"{STREAM_SYSTEM_PROMPT}\n当前场景补充：{scenario_config.proposal_guidance}"),
            HumanMessage(content=json.dumps(payload, ensure_ascii=False)),
        ]
        parser = ProposalStreamParser()
        for response_chunk in self.model.stream(messages):
            parser.feed(_chunk_text(response_chunk.content))
        proposal = parser.finish(profile.user_id, agent_round, scenario)
        assert_private_constraints_absent(
            [proposal.title, *proposal.conditions, *proposal.details.values(), proposal.explanation, proposal.plan],
            profile.hard_constraints,
        )
        for index in range(0, len(proposal.spoken_text), 4):
            emit(proposal.spoken_text[index:index + 4])
        return proposal


def _chunk_text(content: str | list) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, Iterable):
        return str(content or "")
    parts: list[str] = []
    for item in content:
        if isinstance(item, str):
            parts.append(item)
        elif isinstance(item, dict) and isinstance(item.get("text"), str):
            parts.append(item["text"])
    return "".join(parts)
