from __future__ import annotations

import re
import unicodedata


SENSITIVE_TERMS = (
    "痔疮", "怀孕", "月经", "腹泻", "手术", "疾病", "病史", "医生",
    "过敏", "宗教", "家庭矛盾", "经济困难", "负债", "失业",
)


def _normalized(text: str) -> str:
    return "".join(
        character.casefold()
        for character in text
        if not character.isspace() and not unicodedata.category(character).startswith("P")
    )


def _private_markers(constraints: list[str]) -> set[str]:
    joined = "\n".join(constraints)
    markers = {term for term in SENSITIVE_TERMS if term in joined}
    markers.update(
        item.strip()
        for item in re.findall(r"[（(]([^）)]{2,24})[）)]", joined)
        if item.strip()
    )
    for constraint in constraints:
        for clause in re.split(r"[，,。；;！？!?（）()]+", constraint):
            cleaned = re.sub(r"^(?:但是|不过|而且|并且|但)", "", clause).strip()
            if len(_normalized(cleaned)) >= 4:
                markers.add(cleaned)
            markers.update(re.findall(r"(?:在|因|因为)([\u4e00-\u9fff]{2,8})", cleaned))
    for pattern in (
        r"(?:对)?([\u4e00-\u9fff]{1,8})(?:过敏|忌口)",
        r"(?:不能吃|不吃|禁食)([\u4e00-\u9fff]{1,8})",
        r"有([\u4e00-\u9fff]{2,8})(?:，|,|。|$)",
    ):
        markers.update(match for match in re.findall(pattern, joined) if match)
    return {_normalized(item) for item in markers if len(_normalized(item)) >= 2}


def contains_private_constraint(text: str, constraints: list[str]) -> bool:
    normalized = _normalized(text)
    if not normalized or not constraints:
        return False
    exact_constraints = {
        _normalized(item) for item in constraints if len(_normalized(item)) >= 4
    }
    return any(marker in normalized for marker in exact_constraints | _private_markers(constraints))


def public_safe_text(text: str, constraints: list[str]) -> str:
    text = text.strip()
    if not text or not constraints:
        return text
    clauses = [
        clause.strip()
        for clause in re.split(r"[，,。；;！？!?]+|(?:但是|不过|而且|并且|但)", text)
        if clause.strip()
    ]
    return "；".join(
        clause for clause in clauses if not contains_private_constraint(clause, constraints)
    )


def assert_private_constraints_absent(public_texts: list[str], constraints: list[str]) -> None:
    if not constraints:
        return
    if any(contains_private_constraint(text, constraints) for text in public_texts):
        raise ValueError("公开发言包含隐私底线约束")
