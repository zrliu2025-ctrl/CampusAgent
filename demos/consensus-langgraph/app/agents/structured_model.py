from __future__ import annotations

import json
import re
from typing import Protocol, TypeVar

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel


T = TypeVar("T", bound=BaseModel)


class StructuredModel(Protocol):
    def invoke_structured(
        self,
        schema: type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> T: ...


class LangChainStructuredModel:
    def __init__(self, model) -> None:
        self.model = model

    def invoke_structured(
        self,
        schema: type[T],
        system_prompt: str,
        user_prompt: str,
    ) -> T:
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
        try:
            structured = self.model.with_structured_output(schema)
            result = structured.invoke(messages)
            return result if isinstance(result, schema) else schema.model_validate(result)
        except Exception as structured_error:
            fallback_prompt = (
                f"{user_prompt}\n\n只返回一个符合以下 JSON Schema 的 JSON，不要 Markdown：\n"
                f"{json.dumps(schema.model_json_schema(), ensure_ascii=False)}"
            )
            try:
                response = self.model.invoke(
                    [SystemMessage(content=system_prompt), HumanMessage(content=fallback_prompt)]
                )
                return schema.model_validate_json(_extract_json(str(response.content)))
            except Exception as fallback_error:
                raise RuntimeError(
                    f"结构化输出失败: {fallback_error}"
                ) from structured_error


def _extract_json(text: str) -> str:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    try:
        json.loads(cleaned)
        return cleaned
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", cleaned, flags=re.DOTALL)
        if not match:
            raise ValueError("模型响应中没有 JSON")
        return match.group(1)
