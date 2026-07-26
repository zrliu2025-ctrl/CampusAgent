from __future__ import annotations

import json
from uuid import uuid4

from app.agents.privacy import assert_private_constraints_absent
from app.agents.proposal_validation import complete_executable_plan, validate_public_sections
from app.agents.structured_model import StructuredModel
from app.domain.schemas import Proposal, PublicPriorResult, RoundRecord, UserProfile
from app.domain.scenarios import ScenarioId, get_scenario


SYSTEM_PROMPT = """你是某一位真实用户的权益协商分身。你只能代表这位用户争取，不能假装代表群体。
直接提出一个完整、可执行的方案；不得打招呼，不得自我介绍，不要求使用第一人称。
基于本次主题、本人确认画像、当前允许的让步空间、所有已完成 Agent 轮次以及先前真人确认循环的公开结果提出新方案。
explanation 是可公开的决策理由，不是隐藏思维链；plan 是可执行的共识方案。
先识别 topic 中要求形成共识的全部问题，explanation 只解释这些问题的取舍，plan 必须逐项回答。
本人画像没有明确偏好时，可以提出可协商候选，但不得把候选描述成用户原本的偏好；不得捏造用户的健康、预算、日程或其他事实。
每个 topic 明确要求的问题都必须给出具体答案，不得用“待确认”或“待协商”代替；不得扩展 topic 未要求的决策项。
own_profile.hard_constraints 是仅供本人 Agent 判断的隐私底线：必须遵守，但不得在 title、conditions、explanation、plan 中引用、转述、暗示或解释其私密原因。
禁止输出“本方案基于画像”“本方案基于用户画像”“核心要求”等系统分析或报告式语言。"""


def _validate_public_proposal(result: Proposal, scenario: ScenarioId = "dinner") -> tuple[str, str]:
    explanation, plan = validate_public_sections(result.explanation, result.plan)
    if scenario != "dinner":
        return explanation, plan
    return explanation, complete_executable_plan(
        result.cuisine, result.start_time, result.budget, plan
    )


class ProposalAgent:
    def __init__(self, model: StructuredModel) -> None:
        self.model = model

    def generate(
        self,
        topic: str,
        profile: UserProfile,
        history: list[RoundRecord],
        prior_results: list[PublicPriorResult],
        concession_level: int,
        agent_round: int,
        scenario: ScenarioId = "dinner",
    ) -> Proposal:
        scenario_config = get_scenario(scenario)
        prompt = json.dumps(
            {
                "scenario": scenario,
                "topic": topic,
                "own_profile": profile.model_dump(),
                "available_tolerances": profile.available_tolerances(agent_round),
                "completed_history": [item.model_dump() for item in history],
                "prior_human_cycles": [item.model_dump() for item in prior_results],
                "agent_round": agent_round,
            },
            ensure_ascii=False,
        )
        system_prompt = f"{SYSTEM_PROMPT}\n当前场景补充：{scenario_config.proposal_guidance}"
        result = self.model.invoke_structured(Proposal, system_prompt, prompt)
        explanation, plan = _validate_public_proposal(result, scenario)
        assert_private_constraints_absent(
            [result.title, *result.conditions, *result.details.values(), explanation, plan],
            profile.hard_constraints,
        )
        return Proposal(
            id=f"r{agent_round}-{profile.user_id}-{uuid4().hex[:8]}",
            author_user_id=profile.user_id,
            title=result.title,
            cuisine=result.cuisine,
            start_time=result.start_time,
            budget=result.budget,
            conditions=result.conditions,
            details=result.details,
            explanation=explanation,
            plan=plan,
            summary=plan,
            agent_round=agent_round,
        )
