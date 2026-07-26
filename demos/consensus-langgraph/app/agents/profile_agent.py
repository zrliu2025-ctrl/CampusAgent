from __future__ import annotations

import json
from itertools import permutations
import unicodedata

from app.agents.privacy import public_safe_text
from app.agents.structured_model import StructuredModel
from app.domain.schemas import ParticipantInput, UserProfile
from app.domain.scenarios import ScenarioId, get_scenario


SYSTEM_PROMPT = """你是个人权益代理的画像分析器。忠实提取用户已经表达的内容，不替用户做决定。
只输出以下六类语义：participation_mode（参与模式）、explicit_proposal（明确提案）、intent_summary（意图摘要）、public_preferences（可公开偏好）、tolerable_constraints（按顺序排列的可容忍约束）、hard_constraints（底线约束）。
tolerable_constraints：用户允许在讨论后逐步放松的边界，按“更容易接受 -> 更难接受”排序。
hard_constraints：任何方案、任何轮次都不得突破，且属于仅本人 Agent 可用的隐私底线。
普通提案不等于底线。只有客观不可行、健康安全、宗教禁忌，或“不能、没法、无法、绝对、过敏、必须”等明确不可突破语义结合具体对象时，才写入 hard_constraints。
“最好、希望、不太想、预算以内”等默认是偏好或可协商边界，不得仅因出现时间或预算数字就升级为底线。
健康、身体、家庭等私密原因只能写入 hard_constraints，不得复制到 public_preferences；public_preferences 只能保留适合公开讨论的偏好。
示例 1：输入“18:00 吃火锅，人均 80 元以内”时，保留 explicit_proposal 和 public_preferences，hard_constraints=[]。
示例 2：输入“18:00 吃火锅，人均 80 元以内，18:00之前我在开会没法太早！”时，hard_constraints 写为“不能早于 18:00（18:00 前在开会）”；普通 18:00 和 80 元本身仍不是底线。
不得生成 private_context、concession_ladder、disclosure_rules、inferred_items、tolerance、concessions。
用户只说“都可以、都行、随便”且没有任何额外诉求时，participation_mode 为 silent_accept，explicit_proposal 留空。
如果“都可以、都行、随便”还带有任一预算、时间、忌口、异议、底线等约束或诉求，participation_mode 就必须为 active。
时间包括早上、中午、晚上、有空等非数字表达；异议包括不同意、反对等明确表达。
不得替用户猜测未输入的时间、预算、口味或底线；无法确认就留空。"""

REVISION_SYSTEM_PROMPT = SYSTEM_PROMPT + """
这是拒绝候选方案后的画像修订。必须同时考虑 current_confirmed_profile 与 new_feedback：保留旧画像中未被新反馈明确推翻的信息，将补充内容合并到正确字段；冲突时以更具体、更新的反馈为准。
拒绝意味着该用户重新参与协商，因此 participation_mode 必须为 active。hard_constraints 仍是隐私字段；其中的健康、身体、家庭或其他私密原因不得复制到 public_preferences。"""

UNCONDITIONAL_SILENT_STATEMENTS = ("都可以", "都行", "随便", "怎么都行", "没有要求", "没要求")
ENUMERATED_SILENT_STATEMENTS = frozenset(
    f"{separator.join(dimensions)}都{ending}"
    for count in (2, 3)
    for dimensions in permutations(("时间", "预算", "吃什么"), count)
    for separator in ("", "和")
    for ending in ("可以", "行")
)


def _normalize_participation_text(text: str) -> str:
    return "".join(
        character
        for character in text
        if not character.isspace() and not unicodedata.category(character).startswith("P")
    )


def is_exact_unconditional_silent(text: str) -> bool:
    normalized = _normalize_participation_text(text)
    return normalized in UNCONDITIONAL_SILENT_STATEMENTS or normalized in ENUMERATED_SILENT_STATEMENTS


class ProfileAgent:
    def __init__(self, model: StructuredModel) -> None:
        self.model = model

    def generate(
        self,
        participant: ParticipantInput,
        topic: str,
        scenario: ScenarioId = "dinner",
    ) -> UserProfile:
        scenario_config = get_scenario(scenario)
        prompt = json.dumps(
            {
                "scenario": scenario,
                "topic": topic,
                "user_id": participant.user_id,
                "name": participant.name,
                "input": participant.input_text,
            },
            ensure_ascii=False,
        )
        system_prompt = f"{SYSTEM_PROMPT}\n当前场景补充：{scenario_config.profile_guidance}"
        result = self.model.invoke_structured(UserProfile, system_prompt, prompt)
        updates = {
            "user_id": participant.user_id,
            "name": participant.name,
            "model_profile": participant.model_profile,
            "model_override": participant.model_override,
        }
        safe_public_preferences = [
            safe
            for item in result.public_preferences
            if (safe := public_safe_text(item, result.hard_constraints))
        ]
        updates.update(
            {
                "explicit_proposal": public_safe_text(result.explicit_proposal or "", result.hard_constraints) or None,
                "intent_summary": public_safe_text(result.intent_summary, result.hard_constraints),
                "public_preferences": safe_public_preferences,
            }
        )
        if is_exact_unconditional_silent(participant.input_text):
            updates.update({"participation_mode": "silent_accept", "explicit_proposal": None})
        return result.model_copy(update=updates)

    def revise(
        self,
        profile: UserProfile,
        feedback: str,
        topic: str,
        scenario: ScenarioId = "dinner",
    ) -> UserProfile:
        scenario_config = get_scenario(scenario)
        prompt = json.dumps(
            {
                "scenario": scenario,
                "topic": topic,
                "current_confirmed_profile": profile.model_dump(),
                "new_feedback": feedback,
            },
            ensure_ascii=False,
        )
        system_prompt = f"{REVISION_SYSTEM_PROMPT}\n当前场景补充：{scenario_config.profile_guidance}"
        result = self.model.invoke_structured(UserProfile, system_prompt, prompt)
        safe_public_preferences = [
            safe
            for item in result.public_preferences
            if (safe := public_safe_text(item, result.hard_constraints))
        ]
        return result.model_copy(
            update={
                "user_id": profile.user_id,
                "name": profile.name,
                "participation_mode": "active",
                "explicit_proposal": public_safe_text(result.explicit_proposal or "", result.hard_constraints) or None,
                "intent_summary": public_safe_text(result.intent_summary, result.hard_constraints),
                "public_preferences": safe_public_preferences,
                "model_profile": profile.model_profile,
                "model_override": profile.model_override,
            }
        )
