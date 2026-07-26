from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar


T = TypeVar("T")


class ModelTaskError(RuntimeError):
    def __init__(self, stage: str, user_id: str, display_name: str) -> None:
        self.stage = stage
        self.user_id = user_id
        self.public_message = f"{display_name} Agent 的{stage}失败，请重试"
        super().__init__(self.public_message)


def run_model_task(
    operation: Callable[[], T],
    *,
    stage: str,
    user_id: str,
    display_name: str,
    attempts: int = 2,
) -> T:
    last_error: Exception | None = None
    for _ in range(attempts):
        try:
            return operation()
        except Exception as error:
            last_error = error
    raise ModelTaskError(stage, user_id, display_name) from last_error
