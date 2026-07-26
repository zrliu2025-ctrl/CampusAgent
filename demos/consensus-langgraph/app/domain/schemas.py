from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, computed_field, field_validator, model_validator

from app.domain.scenarios import ScenarioId


class ParticipantInput(BaseModel):
    user_id: str
    name: str
    input_text: str
    model_profile: str | None = None
    model_override: str | None = None


class DisclosureRule(BaseModel):
    source: str
    public_form: str


class ConcessionStep(BaseModel):
    level: int = Field(ge=1, le=3)
    dimension: str
    concession: str
    public_form: str


class UserProfile(BaseModel):
    user_id: str
    name: str = ""
    participation_mode: Literal["active", "silent_accept"] = "active"
    explicit_proposal: str | None = None
    intent_summary: str = ""
    public_preferences: list[str] = Field(default_factory=list)
    tolerable_constraints: list[str] = Field(default_factory=list)
    hard_constraints: list[str] = Field(default_factory=list)
    model_profile: str | None = None
    model_override: str | None = None

    @model_validator(mode="after")
    def proposal_requires_active_participation(self) -> "UserProfile":
        if self.explicit_proposal and self.explicit_proposal.strip():
            self.participation_mode = "active"
        return self

    def available_tolerances(self, agent_round: int) -> list[str]:
        if agent_round <= 1:
            return []
        if agent_round == 2:
            return self.tolerable_constraints[:1]
        return self.tolerable_constraints.copy()


class Proposal(BaseModel):
    id: str
    author_user_id: str
    title: str
    cuisine: str = ""
    start_time: str = ""
    budget: str = ""
    explanation: str
    plan: str
    summary: str
    spoken_text: str = ""
    conditions: list[str] = Field(default_factory=list)
    details: dict[str, str] = Field(default_factory=dict)
    agent_round: int = 1

    @model_validator(mode="after")
    def normalize_public_sections(self) -> "Proposal":
        self.explanation = self.explanation.strip()
        self.plan = self.plan.strip()
        if not self.explanation or not self.plan:
            raise ValueError("explanation 与 plan 必须同时非空")
        self.summary = self.plan
        self.spoken_text = f"【解释】{self.explanation}\n【方案】{self.plan}"
        return self


class Evaluation(BaseModel):
    agent_id: str
    proposal_id: str
    decision: Literal["agree", "accept", "reject"]
    satisfaction: int
    public_reason: str = ""
    suggested_revision: str = ""

    @field_validator("decision", mode="before")
    @classmethod
    def normalize_legacy_decision(cls, value: Any) -> Any:
        return "accept" if value == "can_accept" else value

    @field_validator("satisfaction", mode="before")
    @classmethod
    def clamp_satisfaction(cls, value: Any) -> int:
        return max(0, min(100, int(value)))


class ProposalScore(BaseModel):
    proposal: Proposal
    agree_count: int = 0
    acceptable_count: int = 0
    reject_count: int = 0
    average_satisfaction: float
    minimum_satisfaction: int
    is_consensus: bool

    @computed_field
    @property
    def accept_count(self) -> int:
        return self.agree_count + self.acceptable_count


class PublicHumanDecisionCounts(BaseModel):
    accept: int = 0
    reject: int = 0
    timeout: int = 0


class PublicScoreboardMetrics(BaseModel):
    proposal_id: str
    agree_count: int = 0
    acceptable_count: int = 0
    reject_count: int = 0
    average_satisfaction: float
    minimum_satisfaction: int
    is_consensus: bool


class PublicPriorResult(BaseModel):
    human_cycle: int
    agent_round: int
    source: Literal["agent_consensus", "agent_history_best", "none"]
    best_proposal: Proposal | None = None
    best_proposer_user_id: str | None = None
    human_decision_counts: PublicHumanDecisionCounts = Field(default_factory=PublicHumanDecisionCounts)
    scoreboard: PublicScoreboardMetrics | None = None
    public_evaluation_summary: list[str] = Field(default_factory=list)


class RoundRecord(BaseModel):
    agent_round: int
    proposals: list[Proposal] = Field(default_factory=list)
    evaluations: list[Evaluation] = Field(default_factory=list)
    scoreboard: list[ProposalScore] = Field(default_factory=list)


class NegotiationResult(BaseModel):
    proposal: Proposal | None = None
    source: Literal["agent_consensus", "agent_history_best", "none"] = "none"
    agent_round: int = 0
    human_cycle: int = 1
    history: list[RoundRecord] = Field(default_factory=list)
    unresolved_conflicts: list[str] = Field(default_factory=list)


class HumanDecision(BaseModel):
    user_id: str
    decision: Literal["accept", "reject", "timeout"]
    feedback: str = ""


class HumanCycleRecord(BaseModel):
    human_cycle: int
    result: NegotiationResult
    decisions: list[HumanDecision]


class FinalResult(BaseModel):
    status: Literal["consensus", "human_limit_reached", "model_unavailable"]
    proposal: Proposal | None = None
    human_cycle: int
    reached_human_consensus: bool
    unresolved_conflicts: list[str] = Field(default_factory=list)


class CreateSessionRequest(BaseModel):
    scenario: ScenarioId = "dinner"
    topic: str
    participants: list[ParticipantInput]
    max_agent_rounds: int = Field(default=3, ge=1, le=3)
    max_human_cycles: int = Field(default=3, ge=1, le=3)
    mock_mode: bool = False

    @model_validator(mode="after")
    def validate_participant_identity(self) -> "CreateSessionRequest":
        if not 2 <= len(self.participants) <= 100:
            raise ValueError("参与者数量必须在 2 到 100 人之间")
        user_ids = [item.user_id.strip() for item in self.participants]
        if any(not user_id for user_id in user_ids) or len(set(user_ids)) != len(user_ids):
            raise ValueError("用户 ID 必须非空且不能重复")
        return self


class ConfirmProfilesRequest(BaseModel):
    profiles: list[UserProfile]


class SubmitHumanDecisionsRequest(BaseModel):
    decisions: list[HumanDecision]

    @model_validator(mode="after")
    def rejection_requires_feedback(self) -> "SubmitHumanDecisionsRequest":
        missing = [item.user_id for item in self.decisions if item.decision == "reject" and not item.feedback.strip()]
        if missing:
            raise ValueError("拒绝候选方案时必须输入补充信息，以便更新画像")
        return self
