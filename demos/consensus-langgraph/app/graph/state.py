from __future__ import annotations

import operator
from typing import Annotated
from typing_extensions import TypedDict

from app.domain.schemas import (
    Evaluation,
    FinalResult,
    HumanCycleRecord,
    HumanDecision,
    NegotiationResult,
    ParticipantInput,
    Proposal,
    PublicPriorResult,
    RoundRecord,
    UserProfile,
)
from app.domain.scenarios import ScenarioId


class NegotiationState(TypedDict):
    scenario: ScenarioId
    topic: str
    profiles: dict[str, UserProfile]
    active_user_ids: list[str]
    agent_round: int
    max_agent_rounds: int
    proposals: Annotated[list[Proposal], operator.add]
    evaluations: Annotated[list[Evaluation], operator.add]
    history: Annotated[list[RoundRecord], operator.add]
    prior_results: list[PublicPriorResult]
    best_result: NegotiationResult | None
    status: str


class ProposalTaskState(TypedDict):
    scenario: ScenarioId
    topic: str
    profile: UserProfile
    history: list[RoundRecord]
    prior_results: list[PublicPriorResult]
    concession_level: int
    agent_round: int


class EvaluationTaskState(TypedDict):
    scenario: ScenarioId
    topic: str
    profile: UserProfile
    proposals: list[Proposal]


class DinnerState(TypedDict):
    session_id: str
    scenario: ScenarioId
    topic: str
    participants: list[ParticipantInput]
    profiles: dict[str, UserProfile]
    human_cycle: int
    max_human_cycles: int
    max_agent_rounds: int
    negotiation_runs: list[NegotiationResult]
    current_result: NegotiationResult | None
    human_decisions: dict[str, HumanDecision]
    human_history: list[HumanCycleRecord]
    final_result: FinalResult | None
    status: str
    errors: list[str]
