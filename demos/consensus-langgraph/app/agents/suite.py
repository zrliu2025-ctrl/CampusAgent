from __future__ import annotations

import logging
import re
import inspect
from typing import Protocol
from uuid import uuid4

from app.agents.evaluation_agent import EvaluationAgent
from app.agents.model_factory import ModelFactory
from app.agents.privacy import public_safe_text
from app.agents.profile_agent import ProfileAgent, is_exact_unconditional_silent
from app.agents.proposal_agent import ProposalAgent
from app.agents.proposal_stream import StreamingProposalAgent
from app.agents.structured_model import LangChainStructuredModel
from app.domain.ranking import select_best_score
from app.domain.schemas import Evaluation, ParticipantInput, Proposal, PublicPriorResult, RoundRecord, UserProfile
from app.domain.scenarios import ScenarioId


logger = logging.getLogger(__name__)


def invoke_with_scenario(method, *args, scenario: ScenarioId):
    """Call current suites with scenario while keeping older custom suites usable."""
    if "scenario" in inspect.signature(method).parameters:
        return method(*args, scenario=scenario)
    return method(*args)


def _best_public_history_proposal(history: list[RoundRecord]) -> Proposal | None:
    scores = [
        score
        for round_record in history
        for score in round_record.scoreboard
    ]
    if scores:
        return select_best_score(scores).proposal
    return next(
        (
            proposal
            for round_record in reversed(history)
            for proposal in reversed(round_record.proposals)
        ),
        None,
    )


def _first_cuisine(text: str, excluded: set[str] | None = None) -> str | None:
    excluded = excluded or set()
    matches = [
        (text.index(name), name)
        for name in ("火锅", "烤肉", "日料", "简餐")
        if name in text and name not in excluded
    ]
    return min(matches)[1] if matches else None


def _first_time(text: str) -> str | None:
    for match in re.finditer(r"(?<!\d)(\d{1,2})(?::(\d{2})|点)(?!\d)", text):
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        if hour <= 23 and minute <= 59:
            return f"{hour:02d}:{minute:02d}"
    return None


def _first_budget(text: str) -> str | None:
    match = re.search(r"(?<!\d)([1-9]\d{0,3})\s*元(?!\d)", text)
    return f"{match.group(1)} 元以内" if match else None


def _dorm_details(topic: str, own_context: str, public_context: str) -> dict[str, str]:
    context = f"{own_context} {public_context}"
    details: dict[str, str] = {}
    if any(marker in topic for marker in ("作息", "安静", "噪音")):
        quiet_time = _first_time(own_context) or _first_time(public_context) or "23:00"
        details["安静时段"] = f"{quiet_time} 后"
    if any(marker in topic for marker in ("卫生", "值日")):
        cadence = next((item for item in ("每天", "每周", "每两周", "每月") if item in context), "每周")
        details["卫生值日"] = f"{cadence}轮换一次"
    if "公共空间" in topic:
        details["公共空间"] = "使用后恢复整洁，个人物品不占用他人区域"
    if "访客" in topic:
        details["访客规则"] = "来访提前告知，不得影响他人休息，不默认允许留宿"
    if any(marker in topic for marker in ("费用", "水电")):
        details["公共费用"] = "按账单均摊，异常费用共同确认"
    if "公共物品" in topic:
        details["公共物品"] = "采购前确认预算，使用后归位"
    if not details:
        details["共同规则"] = "按已提出的公开要求执行，发生冲突时先暂停并重新确认"
    return details


def _elevator_details(topic: str, own_context: str, public_context: str) -> dict[str, str]:
    details: dict[str, str] = {}
    if any(marker in topic for marker in ("电梯", "建设", "施工", "方案")):
        details["建设方案"] = "采用外挂式方案，施工前完成采光、噪声、结构和通行评估"
    if any(marker in topic for marker in ("费用", "出资", "分摊")):
        details["费用分摊"] = "一二层免缴主体建设费，三层起按楼层受益系数递增分摊"
    if any(marker in topic for marker in ("低层", "补偿", "采光", "噪声")):
        details["低层补偿"] = "设置影响补偿池，依据第三方评估结果向受明显影响住户补偿"
    if any(marker in topic for marker in ("维保", "运行", "使用权", "电费")):
        details["运行维保"] = "基础维保按使用权分摊，运行电费按实际使用计入并按年公示"
    if not details:
        details["利益方案"] = "先完成工程影响评估，再同步确定出资、补偿和后续责任"
    return details


def _shift_details(topic: str, own_context: str, public_context: str) -> dict[str, str]:
    details: dict[str, str] = {}
    if any(marker in topic for marker in ("岗位", "覆盖", "技能")):
        details["岗位覆盖"] = "每个班次先满足最低人数和技能组合，缺口优先公开征集"
    if "夜班" in topic:
        details["夜班分配"] = "按月轮换且每人不超过两次，相邻夜班至少间隔四十八小时"
    if "周末" in topic:
        details["周末排班"] = "按月轮换，每人每月至少保留两个完整周末休息日"
    if any(marker in topic for marker in ("换班", "调班", "临时")):
        details["换班机制"] = "双方确认且技能覆盖不降低时生效，临时缺口先由自愿人员补位"
    if any(marker in topic for marker in ("连续工作", "休息间隔")):
        details["连续工作"] = "连续工作不超过五天，跨班次保证不少于十二小时休息"
    if not details:
        details["排班规则"] = "先满足岗位覆盖，再按负担均衡原则轮换稀缺班次"
    return details


def _care_details(topic: str, own_context: str, public_context: str) -> dict[str, str]:
    details: dict[str, str] = {}
    if any(marker in topic for marker in ("陪护", "照护", "探视")):
        details["日常陪护"] = "建立按周值守表，工作日与周末分别明确主责人和替补人"
    if any(marker in topic for marker in ("费用", "分担", "支出")):
        details["费用分担"] = "固定支出按确认比例分担，临时支出凭票记录并在发生前通知"
    if any(marker in topic for marker in ("就医", "复诊", "用药")):
        details["就医责任"] = "指定一名就医主联系人，无法到场时由当周替补人接续"
    if any(marker in topic for marker in ("紧急", "响应", "突发")):
        details["紧急响应"] = "设置第一和第二联系人，十分钟未响应即自动升级并联系专业服务"
    if "夜间" in topic:
        details["夜间照护"] = "夜间需求按周轮值，无法到场的成员以费用或白天任务等量补偿"
    if not details:
        details["照护安排"] = "为每项刚性照护任务指定主责人、替补人和失联升级路径"
    return details


SCENARIO_PROPOSAL_COPY = {
    "dorm": ("宿舍公约方案", "把已表达的生活边界转化为可执行规则，并为主题中的每个事项给出明确安排。"),
    "elevator": ("加装电梯利益方案", "把不同楼层的受益、出资和受影响程度放入同一套可执行安排。"),
    "shift": ("排班权益方案", "先守住岗位覆盖，再均衡分配夜班、周末班和临时换班负担。"),
    "care": ("家庭照护方案", "先消除无人负责的照护空档，再分配时间、费用和紧急责任。"),
}


def _scenario_details(
    scenario: ScenarioId, topic: str, own_context: str, public_context: str
) -> dict[str, str]:
    builders = {
        "dorm": _dorm_details,
        "elevator": _elevator_details,
        "shift": _shift_details,
        "care": _care_details,
    }
    return builders[scenario](topic, own_context, public_context)  # type: ignore[index]


def _profile_clauses(text: str) -> list[str]:
    return [
        clause.strip(" \t\r\n!！?？")
        for clause in re.split(r"(?:[，,。.;；!！?？]+|但是|不过|但)", text)
        if clause.strip(" \t\r\n!！?？")
    ]


def _normalize_hard_constraint(clause: str) -> str:
    normalized = re.sub(
        r"预算\s*不能\s*超过\s*([1-9]\d{0,3})\s*元",
        r"预算不能超过 \1 元",
        clause,
    )
    return normalized.strip()


def _extract_hard_constraints(text: str) -> list[str]:
    hard: list[str] = []
    time_floor = re.search(
        r"(?P<time>(?:[01]?\d|2[0-3]):[0-5]\d)\s*之前"
        r"(?P<reason>[^，,。.;；!！?？]*?)"
        r"(?:没法|无法|不能)[^，,。.;；!！?？]*?(?:太早|提前|早)",
        text,
    )
    if time_floor:
        start_time = time_floor.group("time")
        reason = time_floor.group("reason").strip()
        if reason.startswith("我"):
            reason = reason[1:]
        context = f"{start_time} 前{reason}" if reason else f"{start_time} 前客观不可行"
        hard.append(f"不能早于 {start_time}（{context}）")

    for clause in _profile_clauses(text):
        if time_floor and "之前" in clause and any(marker in clause for marker in ("没法", "无法", "不能")):
            continue
        health_or_safety = any(marker in clause for marker in ("过敏", "忌口", "危及健康", "医生要求"))
        religious = "清真" in clause and any(
            marker in clause for marker in ("必须", "只能", "只要", "不能", "不得", "宗教")
        )
        explicitly_inviolable = any(
            marker in clause for marker in ("不能", "没法", "无法", "不得", "绝对", "必须", "底线")
        )
        if health_or_safety or religious or explicitly_inviolable:
            hard.append(_normalize_hard_constraint(clause))
    return list(dict.fromkeys(hard))


class AgentSuite(Protocol):
    def generate_profile(self, participant: ParticipantInput, topic: str, scenario: ScenarioId = "dinner") -> UserProfile: ...
    def revise_profile(self, profile: UserProfile, feedback: str, topic: str, scenario: ScenarioId = "dinner") -> UserProfile: ...
    def generate_proposal(self, topic: str, profile: UserProfile, history: list[RoundRecord], prior_results: list[PublicPriorResult], concession_level: int, agent_round: int, scenario: ScenarioId = "dinner") -> Proposal: ...
    def generate_proposal_stream(self, topic: str, profile: UserProfile, history: list[RoundRecord], prior_results: list[PublicPriorResult], concession_level: int, agent_round: int, emit, scenario: ScenarioId = "dinner") -> Proposal: ...
    def evaluate(self, topic: str, profile: UserProfile, proposals: list[Proposal], scenario: ScenarioId = "dinner") -> list[Evaluation]: ...


class ModelAgentSuite:
    def __init__(self, factory: ModelFactory) -> None:
        self.factory = factory

    def _model(self, profile_name: str | None, model_override: str | None):
        return LangChainStructuredModel(self.factory.create(profile_name, model_override))

    def generate_profile(self, participant: ParticipantInput, topic: str, scenario: ScenarioId = "dinner") -> UserProfile:
        return ProfileAgent(self._model(participant.model_profile, participant.model_override)).generate(participant, topic, scenario)

    def revise_profile(self, profile: UserProfile, feedback: str, topic: str, scenario: ScenarioId = "dinner") -> UserProfile:
        return ProfileAgent(self._model(profile.model_profile, profile.model_override)).revise(
            profile, feedback, topic, scenario
        )

    def generate_proposal(self, topic: str, profile: UserProfile, history: list[RoundRecord], prior_results: list[PublicPriorResult], concession_level: int, agent_round: int, scenario: ScenarioId = "dinner") -> Proposal:
        return ProposalAgent(self._model(profile.model_profile, profile.model_override)).generate(
            topic, profile, history, prior_results, concession_level, agent_round, scenario
        )

    def generate_proposal_stream(self, topic: str, profile: UserProfile, history: list[RoundRecord], prior_results: list[PublicPriorResult], concession_level: int, agent_round: int, emit, scenario: ScenarioId = "dinner") -> Proposal:
        raw_model = self.factory.create(profile.model_profile, profile.model_override)
        try:
            return StreamingProposalAgent(raw_model).stream(
                topic, profile, history, prior_results, concession_level, agent_round, emit, scenario
            )
        except (TypeError, ValueError) as stream_error:
            try:
                proposal = self.generate_proposal(
                    topic, profile, history, prior_results, concession_level, agent_round, scenario
                )
            except (TypeError, ValueError) as structured_error:
                logger.warning(
                    "Using privacy-safe local proposal fallback for user %s after %s / %s",
                    profile.user_id,
                    type(stream_error).__name__,
                    type(structured_error).__name__,
                )
                proposal = MockAgentSuite().generate_proposal(
                    topic, profile, history, prior_results, concession_level, agent_round, scenario
                )
            for index in range(0, len(proposal.spoken_text), 4):
                emit(proposal.spoken_text[index:index + 4])
            return proposal

    def evaluate(self, topic: str, profile: UserProfile, proposals: list[Proposal], scenario: ScenarioId = "dinner") -> list[Evaluation]:
        return EvaluationAgent(self._model(profile.model_profile, profile.model_override)).evaluate(topic, profile, proposals, scenario)


class MockAgentSuite:
    """显式演示模式。行为确定、可测试，不伪装成真实模型。"""

    TOLERANCE_MARKERS = ("可以晚一点", "时间可调整", "可调整", "可以商量", "可商量", "可改", "可换", "能接受")
    TOLERANCE_NEGATIONS = ("不可以", "不能", "不得", "不接受", "不可", "无法", "没法")

    def generate_profile(self, participant: ParticipantInput, topic: str, scenario: ScenarioId = "dinner") -> UserProfile:
        text = participant.input_text.strip()
        silent = is_exact_unconditional_silent(text)
        hard = _extract_hard_constraints(text)
        public_text = public_safe_text(text, hard)
        explicit = (
            public_text
            if (
                scenario != "dinner" and not silent and bool(public_text)
            ) or (
                scenario == "dinner" and "吃" in public_text and any(char.isdigit() for char in public_text)
            )
            else None
        )
        public = [] if silent or not public_text else [public_text]
        clauses = _profile_clauses(text)
        tolerable = [
            clause
            for clause in clauses
            if not silent
            and any(marker in clause for marker in self.TOLERANCE_MARKERS)
            and not any(negation in clause for negation in self.TOLERANCE_NEGATIONS)
        ]
        return UserProfile(
            user_id=participant.user_id,
            name=participant.name,
            participation_mode="silent_accept" if silent else "active",
            explicit_proposal=explicit,
            intent_summary="默认参与所有可行方案" if silent else public_text,
            public_preferences=public,
            tolerable_constraints=tolerable,
            hard_constraints=hard,
            model_profile=participant.model_profile,
            model_override=participant.model_override,
        )

    def revise_profile(self, profile: UserProfile, feedback: str, topic: str, scenario: ScenarioId = "dinner") -> UserProfile:
        supplemental = self.generate_profile(
            ParticipantInput(
                user_id=profile.user_id,
                name=profile.name,
                input_text=feedback,
                model_profile=profile.model_profile,
                model_override=profile.model_override,
            ),
            topic,
            scenario,
        )
        safe_feedback = public_safe_text(feedback, supplemental.hard_constraints)
        return profile.model_copy(
            update={
                "participation_mode": "active",
                "explicit_proposal": supplemental.explicit_proposal or profile.explicit_proposal,
                "intent_summary": "\n".join(dict.fromkeys(filter(None, [profile.intent_summary, safe_feedback]))),
                "public_preferences": list(dict.fromkeys([*profile.public_preferences, *supplemental.public_preferences])),
                "tolerable_constraints": list(dict.fromkeys([*profile.tolerable_constraints, *supplemental.tolerable_constraints])),
                "hard_constraints": list(dict.fromkeys([*profile.hard_constraints, *supplemental.hard_constraints])),
            }
        )

    def generate_proposal(self, topic: str, profile: UserProfile, history: list[RoundRecord], prior_results: list[PublicPriorResult], concession_level: int, agent_round: int, scenario: ScenarioId = "dinner") -> Proposal:
        concessions = profile.available_tolerances(agent_round)
        own_context = " ".join(
            [*concessions, profile.explicit_proposal or "", *profile.public_preferences, profile.intent_summary]
        )
        excluded_cuisines = {
            cuisine
            for cuisine in ("火锅", "烤肉", "日料", "简餐")
            if any(marker + cuisine in profile.intent_summary for marker in ("不要", "不吃", "不想吃", "拒绝"))
        }
        history_candidate = _best_public_history_proposal(history)
        public_candidate_texts = [
            proposal.spoken_text
            for proposal in (
                history_candidate,
                *(
                    result.best_proposal
                    for result in sorted(prior_results, key=lambda item: item.human_cycle, reverse=True)
                ),
            )
            if proposal is not None
        ]
        public_context = " ".join(public_candidate_texts)

        if scenario != "dinner":
            details = _scenario_details(scenario, topic, own_context, public_context)
            plan = "；".join(f"{name}：{value}" for name, value in details.items()) + "。"
            title_suffix, explanation = SCENARIO_PROPOSAL_COPY[scenario]  # type: ignore[index]
            return Proposal(
                id=f"r{agent_round}-{profile.user_id}-{uuid4().hex[:8]}",
                author_user_id=profile.user_id,
                title=f"{profile.name}的{title_suffix}",
                details=details,
                explanation=explanation,
                plan=plan,
                summary=plan,
                agent_round=agent_round,
            )

        cuisine = (
            _first_cuisine(own_context, excluded_cuisines)
            or _first_cuisine(public_context, excluded_cuisines)
            or "待确认"
        )
        start_time = _first_time(own_context) or _first_time(public_context) or "待确认"
        budget = _first_budget(own_context) or _first_budget(public_context) or "待确认"

        if cuisine == start_time == budget == "待确认":
            explanation = "当前没有已明确的公开选择，餐饮类型、时间和预算都需确认。"
        else:
            explanation = "已明确的公开选择直接保留，未明确的细节继续待确认。"
        plan_parts = [
            "餐饮类型待确认" if cuisine == "待确认" else f"餐饮类型为{cuisine}",
            "时间待确认" if start_time == "待确认" else f"时间为{start_time}",
            "预算待确认" if budget == "待确认" else f"人均预算为{budget}",
        ]
        plan = "；".join(plan_parts) + "。"
        return Proposal(
            id=f"r{agent_round}-{profile.user_id}-{uuid4().hex[:8]}",
            author_user_id=profile.user_id,
            title=f"{profile.name}的{start_time}{cuisine}方案",
            cuisine=cuisine,
            start_time=start_time,
            budget=budget,
            explanation=explanation,
            plan=plan,
            summary=plan,
            agent_round=agent_round,
        )

    def generate_proposal_stream(self, topic: str, profile: UserProfile, history: list[RoundRecord], prior_results: list[PublicPriorResult], concession_level: int, agent_round: int, emit, scenario: ScenarioId = "dinner") -> Proposal:
        proposal = self.generate_proposal(
            topic, profile, history, prior_results, concession_level, agent_round, scenario
        )
        for index in range(0, len(proposal.spoken_text), 4):
            emit(proposal.spoken_text[index:index + 4])
        return proposal

    def evaluate(self, topic: str, profile: UserProfile, proposals: list[Proposal], scenario: ScenarioId = "dinner") -> list[Evaluation]:
        constraints = " ".join([*profile.hard_constraints, *profile.public_preferences, profile.intent_summary])
        results: list[Evaluation] = []
        for proposal in proposals:
            if scenario == "dorm":
                allows_forbidden_guest = "允许留宿" in proposal.plan and any(
                    marker in constraints for marker in ("不能留宿", "不允许留宿", "不能接受陌生人留宿")
                )
                misses_required_quiet = "必须安静" in constraints and "安静" not in proposal.plan
                reject = allows_forbidden_guest or misses_required_quiet
            elif scenario == "elevator":
                reject = (
                    any(marker in constraints for marker in ("不能遮挡", "不能影响采光"))
                    and "采光" not in proposal.plan
                ) or (
                    "必须补偿" in constraints and "补偿" not in proposal.plan
                )
            elif scenario == "shift":
                reject = (
                    any(marker in constraints for marker in ("不能夜班", "无法夜班"))
                    and "夜班" in proposal.plan
                    and "自愿" not in proposal.plan
                ) or (
                    "连续工作不能超过" in constraints and "连续工作" not in proposal.plan
                )
            elif scenario == "care":
                reject = (
                    "不能夜间陪护" in constraints and "夜间" in proposal.plan and "替补" not in proposal.plan
                ) or (
                    "必须有人响应" in constraints and "紧急响应" not in proposal.plan
                )
            else:
                rejects_hotpot = "火锅" in proposal.cuisine and any(marker in constraints for marker in ("不吃火锅", "不想吃火锅", "火锅过敏"))
                rejects_time = proposal.start_time.startswith("18:") and "太早" in constraints
                reject = rejects_hotpot or rejects_time
            own = proposal.author_user_id == profile.user_id
            results.append(
                Evaluation(
                    agent_id=profile.user_id,
                    proposal_id=proposal.id,
                    decision="reject" if reject else ("agree" if own else "accept"),
                    satisfaction=25 if reject else (92 if own else 78),
                    public_reason="该方案触及已确认约束" if reject else "该方案可以接受",
                    suggested_revision="请调整触及本人约束的安排" if reject else "",
                )
            )
        return results
