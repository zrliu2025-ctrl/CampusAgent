from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


ScenarioId = Literal["dinner", "dorm", "elevator", "shift", "care"]


@dataclass(frozen=True)
class ScenarioConfig:
    id: ScenarioId
    product_name: str
    navigation_label: str
    setup_title: str
    topic_label: str
    default_topic: str
    focus_dimensions: frozenset[str]
    participant_examples: tuple[str, ...]
    initial_proposal_example: str
    profile_guidance: str
    proposal_guidance: str
    evaluation_guidance: str
    hard_constraint_placeholder: str
    rejection_placeholder: str


SCENARIOS: dict[ScenarioId, ScenarioConfig] = {
    "dinner": ScenarioConfig(
        id="dinner",
        product_name="聚餐共识",
        navigation_label="聚餐共识",
        setup_title="创建聚餐会话",
        topic_label="聚餐主题",
        default_topic="今晚聚餐：确定吃什么和几点开始",
        focus_dimensions=frozenset({"餐饮类型", "开始时间", "预算"}),
        participant_examples=(
            "18:00 吃火锅，人均 80 元以内",
            "六点太早，七点以后更合适",
            "都可以",
        ),
        initial_proposal_example="18:00 吃火锅",
        profile_guidance="重点识别时间、预算、口味、忌口与参与意愿。健康和身体原因属于隐私底线。",
        proposal_guidance=(
            "提出完整聚餐方案，逐项回答主题要求的餐饮类型、开始时间和预算。plan 必须给出明确答案，"
            "不得以待确认或待协商代替；不得扩展 topic 未要求的决策项。"
        ),
        evaluation_guidance="按本人已确认的时间、预算、口味和底线评价聚餐候选。",
        hard_constraint_placeholder="例如：不能早于 18:00（此前在开会）；身体原因不能吃辣",
        rejection_placeholder="例如：其实我不想吃火锅",
    ),
    "dorm": ScenarioConfig(
        id="dorm",
        product_name="寝约",
        navigation_label="寝约",
        setup_title="创建宿舍公约会话",
        topic_label="公约主题",
        default_topic="制定宿舍公约：确定作息、卫生和公共空间规则",
        focus_dimensions=frozenset(
            {"作息", "卫生", "噪音", "访客", "费用", "公共物品", "公共空间", "个人边界"}
        ),
        participant_examples=(
            "希望 23:00 后保持安静，卫生每周轮换一次",
            "可以晚睡，但接电话和打游戏请戴耳机；值日时间可以商量",
            "都可以",
        ),
        initial_proposal_example="23:00 后保持安静，卫生每周轮换一次",
        profile_guidance=(
            "宿舍场景重点识别作息、卫生、噪音、访客、公共物品、费用、空调照明、学习休息和个人空间。"
            "健康、家庭、经济等私密原因只能进入隐私底线，不得进入公开偏好。"
        ),
        proposal_guidance=(
            "提出一份可执行的宿舍公约，逐项回答主题要求；规则应给出时间、轮换方式、行为边界或例外处理，"
            "不得只写原则或待协商。只处理 topic 明确列出的议题，不得主动扩展费用、访客、公共物品或"
            "个人空间等未要求事项。details 必须以键值对逐项列出每个主题事项及其最终规则，并与 plan 完全一致。"
        ),
        evaluation_guidance="按本人作息、生活边界、可容忍范围和隐私底线评价宿舍公约候选。",
        hard_constraint_placeholder="例如：23:00 后必须安静（存在睡眠健康问题）；不能接受陌生人留宿",
        rejection_placeholder="例如：23:00 仍然太晚，我需要更早进入安静时段",
    ),
    "elevator": ScenarioConfig(
        id="elevator",
        product_name="梯议",
        navigation_label="梯议",
        setup_title="创建加装电梯利益协商",
        topic_label="协商事项",
        default_topic="老旧小区加装电梯：确定建设方案、费用分摊、低层补偿和后续维保",
        focus_dimensions=frozenset(
            {"建设方案", "费用分摊", "低层补偿", "采光噪声", "施工影响", "使用权", "运行维保"}
        ),
        participant_examples=(
            "住在六楼，家中出行需求迫切，支持加装；建设费最多承担 4 万元",
            "住在一楼，担心采光、噪声和施工影响；完成第三方评估并有合理补偿才可接受",
            "住在三楼，原则上同意；希望按楼层受益递增分摊，维保费按使用权承担",
        ),
        initial_proposal_example="按楼层受益递增分摊，并设置低层影响补偿",
        profile_guidance=(
            "重点识别楼层、加装立场、可承担费用、采光噪声与施工顾虑、补偿诉求、使用权和维保边界。"
            "家庭健康、经济能力和真实心理补偿底价只进入隐私底线，对外只能表达可接受条件。"
        ),
        proposal_guidance=(
            "提出可落地的加装电梯利益方案，逐项回答 topic 中的建设方式、费用分摊、低层补偿、施工减损、"
            "使用权和运行维保。核心是处理不同楼层收益与负担不对称；不得披露住户的经济、健康或补偿底价。"
            "只处理 topic 明确列出的事项，details 必须逐项列出最终安排并与 plan 一致。"
        ),
        evaluation_guidance=(
            "按本人楼层利益、费用承受边界、采光噪声顾虑、补偿条件和隐私底线评价方案；多数支持不能覆盖本人底线。"
        ),
        hard_constraint_placeholder="例如：家庭最多只能承担 4 万元（经济原因仅本人 Agent 可见）；不能接受遮挡主要采光",
        rejection_placeholder="例如：补偿机制仍不明确，无法接受当前费用分摊比例",
    ),
    "shift": ScenarioConfig(
        id="shift",
        product_name="班衡",
        navigation_label="班衡",
        setup_title="创建排班权益协商",
        topic_label="排班任务",
        default_topic="下月排班：确保岗位覆盖，并确定夜班、周末班和临时换班规则",
        focus_dimensions=frozenset(
            {"岗位覆盖", "夜班", "周末班", "连续工作", "休息间隔", "技能要求", "临时换班"}
        ),
        participant_examples=(
            "白班优先，每月最多 2 个夜班；周三晚固定无法到岗",
            "可以承担夜班，但周末至少保留一天休息；必要时可以和同技能同事换班",
            "希望周末班少一些，连续工作不能超过 5 天，其他可以协调",
        ),
        initial_proposal_example="满足岗位覆盖，并限制夜班次数与连续工作天数",
        profile_guidance=(
            "重点识别可用时段、班次偏好、夜班与周末班上限、连续工作天数、技能资质和可换班范围。"
            "健康、照护、家庭和其他私人原因只能进入隐私底线，公开信息只表达不可用时段或排班边界。"
        ),
        proposal_guidance=(
            "提出可执行的排班规则，先满足每个时段的最低岗位覆盖和技能组合，再明确夜班、周末班、连续工作、"
            "休息间隔及临时换班机制。不得公开员工无法到岗的私密原因。只处理 topic 中的事项，"
            "details 必须逐项列出规则并与 plan 一致。"
        ),
        evaluation_guidance=(
            "按本人可用时间、班次负担、技能限制、可容忍换班范围和隐私底线评价，同时不得接受导致岗位覆盖不足的方案。"
        ),
        hard_constraint_placeholder="例如：周三晚绝对无法到岗（家庭原因只向本人 Agent 公开）；连续工作不能超过 5 天",
        rejection_placeholder="例如：夜班仍然超过我能承受的上限，需要重新分配",
    ),
    "care": ScenarioConfig(
        id="care",
        product_name="安护",
        navigation_label="安护",
        setup_title="创建家庭照护责任协商",
        topic_label="照护任务",
        default_topic="下月照护计划：确定陪护时间、费用分担、就医与紧急响应责任",
        focus_dimensions=frozenset(
            {"日常陪护", "夜间照护", "费用分担", "就医", "用药", "紧急响应", "替补机制"}
        ),
        participant_examples=(
            "工作日在外地，可以承担 40% 的费用，周末每月回去两次",
            "离家较近，可以负责平日就医，但不能长期承担夜间陪护",
            "目前经济压力较大，可以多承担做饭、采购和日常探视",
        ),
        initial_proposal_example="明确每周陪护表、费用比例和两级紧急联系人",
        profile_guidance=(
            "重点识别可投入时间、距离、可承担费用、可执行照护任务、夜间能力、就医和紧急响应范围。"
            "收入、健康、家庭关系和无法照护的私密原因只能进入隐私底线，不得进入公开偏好。"
        ),
        proposal_guidance=(
            "提出连续可执行的家庭照护计划，逐项明确日常陪护、费用分担、就医负责人、紧急响应和无人可到场时的替补机制。"
            "不得把责任模糊地写成轮流负责，也不得披露家庭成员的收入、健康或关系隐私。只处理 topic 中的事项，"
            "details 必须逐项列出安排并与 plan 一致。"
        ),
        evaluation_guidance=(
            "按本人真实可投入时间、费用承受范围、可执行任务和隐私底线评价，并检查老人是否存在无人照护或无人响应的空档。"
        ),
        hard_constraint_placeholder="例如：工作日无法到场（工作原因只向本人 Agent 公开）；每月费用最多承担 2000 元",
        rejection_placeholder="例如：周二晚仍然没有人负责，当前方案存在照护空档",
    ),
}


def get_scenario(scenario: str) -> ScenarioConfig:
    try:
        return SCENARIOS[scenario]  # type: ignore[index]
    except KeyError as error:
        raise ValueError(f"未知共识场景：{scenario}") from error
