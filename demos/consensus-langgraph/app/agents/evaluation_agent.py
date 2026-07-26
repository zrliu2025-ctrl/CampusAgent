from __future__ import annotations

import json

from pydantic import BaseModel, Field

from app.agents.structured_model import StructuredModel
from app.domain.schemas import Evaluation, Proposal, UserProfile
from app.domain.scenarios import ScenarioId, get_scenario


class EvaluationBatch(BaseModel):
    evaluations: list[Evaluation] = Field(default_factory=list)


SYSTEM_PROMPT = """你是某一位真实用户的权益协商分身。请一次评价当前主题下的全部候选方案。
每个方案只给出 agree、accept 或 reject，以及 0-100 满意度。
硬底线被触发必须 reject。不是首选但愿意接受则 accept。
不要生成评价理由或修改建议，public_reason 和 suggested_revision 留空。
不得因为多数人喜欢而牺牲本人已确认的底线。"""


class EvaluationAgent:
    def __init__(self, model: StructuredModel) -> None:
        self.model = model

    def evaluate(
        self,
        topic: str,
        profile: UserProfile,
        proposals: list[Proposal],
        scenario: ScenarioId = "dinner",
    ) -> list[Evaluation]:
        scenario_config = get_scenario(scenario)
        prompt = json.dumps(
            {
                "scenario": scenario,
                "own_profile": profile.model_dump(exclude={"intent_summary", "model_profile", "model_override"}),
                "own_goal": profile.intent_summary,
                "proposals": [item.model_dump() for item in proposals],
            },
            ensure_ascii=False,
        )
        system_prompt = f"{SYSTEM_PROMPT}\n当前场景补充：{scenario_config.evaluation_guidance}"
        batch = self.model.invoke_structured(EvaluationBatch, system_prompt, prompt)
        by_id = {item.proposal_id: item for item in batch.evaluations}
        normalized: list[Evaluation] = []
        for proposal in proposals:
            item = by_id.get(proposal.id)
            if item is None:
                item = Evaluation(
                    agent_id=profile.user_id,
                    proposal_id=proposal.id,
                    decision="reject",
                    satisfaction=0,
                    public_reason="模型未能可靠评价该方案",
                )
            normalized.append(
                item.model_copy(
                    update={
                        "agent_id": profile.user_id,
                        "proposal_id": proposal.id,
                        "public_reason": "",
                        "suggested_revision": "",
                    }
                )
            )
        return normalized
