from __future__ import annotations

import re


GREETING_OR_INTRO_PHRASES = ("大家好", "你好", "您好", "我是", "先说一下")
REPORT_STYLE_PHRASES = ("本方案基于", "基于用户画像", "核心要求", "用户画像显示", "分析如下")


def validate_public_sections(explanation: str, plan: str) -> tuple[str, str]:
    explanation = explanation.strip()
    plan = plan.strip()
    if not explanation or not plan:
        raise ValueError("真实提案的 explanation 与 plan 必须非空")
    for text in (explanation, plan):
        if any(phrase in text for phrase in GREETING_OR_INTRO_PHRASES):
            raise ValueError("公开提案不得包含问候或自我介绍")
        if any(phrase in text for phrase in REPORT_STYLE_PHRASES):
            raise ValueError("公开提案不得包含报告腔")
    return explanation, plan


def _time_minutes(text: str) -> set[int]:
    values: set[int] = set()
    for match in re.finditer(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)", text):
        values.add(int(match.group(1)) * 60 + int(match.group(2)))
    for match in re.finditer(r"(?<!\d)(\d{1,2})点(?:(半)|([0-5]?\d)分?)?", text):
        hour = int(match.group(1))
        minute = 30 if match.group(2) else int(match.group(3) or 0)
        context = text[max(0, match.start() - 3):match.start()]
        if hour < 12 and any(marker in context for marker in ("晚上", "晚", "下午")):
            hour += 12
        if hour <= 23 and minute <= 59:
            values.add(hour * 60 + minute)
    return values


def _dimension_present(field_name: str, value: str, plan: str) -> bool:
    pending = value == "待确认"
    if field_name == "cuisine":
        if pending:
            return "待确认" in plan and any(marker in plan for marker in ("餐饮类型", "菜系"))
        known = ("火锅", "烤肉", "日料", "简餐", "中餐", "西餐", "烧烤", "自助餐")
        expected = [item for item in known if item in value]
        return value in plan or any(item in plan for item in expected)
    if field_name == "start_time":
        if pending:
            return "待确认" in plan and "时间" in plan
        expected_times = _time_minutes(value)
        return value in plan or bool(expected_times & _time_minutes(plan))
    if pending:
        return "待确认" in plan and "预算" in plan
    amounts = re.findall(r"(?<!\d)[1-9]\d{0,3}(?!\d)", value)
    return value in plan or any(amount in plan for amount in amounts)


def complete_executable_plan(cuisine: str, start_time: str, budget: str, plan: str) -> str:
    values = {
        "cuisine": cuisine.strip(),
        "start_time": start_time.strip(),
        "budget": budget.strip(),
    }
    for field_name, value in values.items():
        if not value:
            raise ValueError(f"提案元数据缺少 {field_name}")

    labels = {"cuisine": "餐饮类型", "start_time": "时间", "budget": "预算"}
    missing = [
        f"{labels[field_name]}：{value}"
        for field_name, value in values.items()
        if not _dimension_present(field_name, value, plan)
    ]
    if not missing:
        return plan
    return f"{plan.rstrip('。；; ')}；{'；'.join(missing)}。"


def validate_executable_plan(cuisine: str, start_time: str, budget: str, plan: str) -> None:
    complete_executable_plan(cuisine, start_time, budget, plan)


def parse_public_speech(spoken_text: str) -> tuple[str, str]:
    prefix = "【解释】"
    separator = "\n【方案】"
    if not spoken_text.startswith(prefix) or spoken_text.count(separator) != 1:
        raise ValueError("提案流必须包含严格的【解释】与【方案】两行标签")
    explanation, plan = spoken_text[len(prefix):].split(separator, 1)
    if "\n" in explanation or "\r" in explanation or "\n" in plan or "\r" in plan:
        raise ValueError("提案流必须包含严格的【解释】与【方案】两行标签")
    if not explanation.strip():
        raise ValueError("提案流的解释不能为空")
    if not plan.strip():
        raise ValueError("提案流的方案不能为空")
    return validate_public_sections(explanation, plan)
