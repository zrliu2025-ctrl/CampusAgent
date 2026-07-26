from __future__ import annotations

import json
from collections.abc import Iterable

from fastapi.responses import StreamingResponse


def encode_sse(event: dict) -> bytes:
    payload = json.dumps(event, ensure_ascii=False, separators=(",", ":"))
    return f"data: {payload}\n\n".encode("utf-8")


def sse_response(events: Iterable[dict]) -> StreamingResponse:
    return StreamingResponse(
        (encode_sse(event) for event in events),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
