from __future__ import annotations

import logging
from pathlib import Path
import sqlite3
from uuid import uuid4

from fastapi.encoders import jsonable_encoder
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from app.agents.model_factory import ModelFactory, ModelRegistry
from app.agents.suite import MockAgentSuite, ModelAgentSuite
from app.domain.schemas import (
    ConfirmProfilesRequest,
    CreateSessionRequest,
    SubmitHumanDecisionsRequest,
)
from app.graph.parent import build_parent_graph, initial_parent_state
from app.graph.task_retry import ModelTaskError


logger = logging.getLogger(__name__)


class SessionService:
    def __init__(self, data_dir: str | Path, model_config_path: str | Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.registry = ModelRegistry.from_yaml(model_config_path)
        self.connection = sqlite3.connect(self.data_dir / "checkpoints.db", check_same_thread=False)
        schema_types = (
            "ParticipantInput", "UserProfile", "Proposal", "Evaluation",
            "ProposalScore", "RoundRecord", "NegotiationResult", "HumanDecision",
            "HumanCycleRecord", "FinalResult",
        )
        serializer = JsonPlusSerializer(
            allowed_msgpack_modules=[("app.domain.schemas", name) for name in schema_types]
        )
        self.checkpointer = SqliteSaver(self.connection, serde=serializer)
        self.checkpointer.setup()
        self.graphs = {
            "mock": build_parent_graph(MockAgentSuite(), self.checkpointer),
            "live": build_parent_graph(
                ModelAgentSuite(ModelFactory(self.registry)), self.checkpointer
            ),
        }

    @staticmethod
    def _mode(session_id: str) -> str:
        mode = session_id.split("-", 1)[0]
        if mode not in {"mock", "live"}:
            raise KeyError(session_id)
        return mode

    @staticmethod
    def _config(session_id: str) -> dict:
        return {"configurable": {"thread_id": session_id}, "recursion_limit": 100}

    def create_session(self, request: CreateSessionRequest) -> dict:
        mode, session_id, state = self._new_session(request)
        result = self.graphs[mode].invoke(state, self._config(session_id))
        return self._response(session_id, result)

    def _new_session(self, request: CreateSessionRequest) -> tuple[str, str, dict]:
        mode = "mock" if request.mock_mode else "live"
        session_id = f"{mode}-{uuid4().hex}"
        state = initial_parent_state(
            session_id,
            request.topic,
            request.participants,
            request.max_agent_rounds,
            request.max_human_cycles,
            request.scenario,
        )
        return mode, session_id, state

    def create_session_stream(self, request: CreateSessionRequest):
        mode, session_id, state = self._new_session(request)
        graph = self.graphs[mode]
        config = self._config(session_id)

        def generate():
            yield {
                "type": "session_started",
                "session_id": session_id,
                "mock_mode": request.mock_mode,
                "scenario": request.scenario,
                "total": len(request.participants),
            }
            try:
                for stream_mode, payload in graph.stream(
                    state,
                    config,
                    stream_mode=["custom", "values"],
                ):
                    if stream_mode == "custom":
                        yield jsonable_encoder(payload)
                snapshot = graph.get_state(config)
                yield {"type": "state", "state": self._response(session_id, snapshot.values)}
            except Exception:
                logger.exception("Session creation stream failed for %s", session_id)
                yield {"type": "error", "message": "画像生成失败，请检查服务端日志"}

        return generate()

    def confirm_profiles(self, session_id: str, request: ConfirmProfilesRequest) -> dict:
        graph = self.graphs[self._mode(session_id)]
        result = graph.invoke(
            Command(resume={"profiles": [item.model_dump() for item in request.profiles]}),
            self._config(session_id),
        )
        return self._response(session_id, result)

    def confirm_profiles_stream(self, session_id: str, request: ConfirmProfilesRequest):
        return self._stream_command(
            session_id,
            Command(resume={"profiles": [item.model_dump() for item in request.profiles]}),
        )

    def submit_decisions(self, session_id: str, request: SubmitHumanDecisionsRequest) -> dict:
        graph = self.graphs[self._mode(session_id)]
        result = graph.invoke(
            Command(resume={"decisions": [item.model_dump() for item in request.decisions]}),
            self._config(session_id),
        )
        return self._response(session_id, result)

    def submit_decisions_stream(self, session_id: str, request: SubmitHumanDecisionsRequest):
        return self._stream_command(
            session_id,
            Command(resume={"decisions": [item.model_dump() for item in request.decisions]}),
        )

    def _stream_command(self, session_id: str, command: Command):
        graph = self.graphs[self._mode(session_id)]
        config = self._config(session_id)

        def generate():
            try:
                for mode, payload in graph.stream(
                    command,
                    config,
                    stream_mode=["custom", "values"],
                ):
                    if mode == "custom":
                        yield jsonable_encoder(payload)
                snapshot = graph.get_state(config)
                yield {"type": "state", "state": self._response(session_id, snapshot.values)}
            except Exception as error:
                logger.exception("Session stream failed for %s", session_id)
                message = (
                    error.public_message
                    if isinstance(error, ModelTaskError)
                    else "协商执行失败，请检查服务端日志"
                )
                yield {"type": "error", "message": message}

        return generate()

    def get_session(self, session_id: str) -> dict:
        graph = self.graphs[self._mode(session_id)]
        snapshot = graph.get_state(self._config(session_id))
        if not snapshot.values:
            raise KeyError(session_id)
        return self._response(session_id, snapshot.values)

    def _response(self, session_id: str, state: dict) -> dict:
        payload = jsonable_encoder({key: value for key, value in state.items() if key != "__interrupt__"})
        payload["session_id"] = session_id
        payload["mock_mode"] = self._mode(session_id) == "mock"
        payload["pending_action"] = {
            "awaiting_profiles": "profile_confirmation",
            "awaiting_revised_profiles": "profile_reconfirmation",
            "awaiting_humans": "human_confirmation",
        }.get(payload.get("status"))
        payload["participants"] = [
            {"user_id": item["user_id"], "name": item["name"]}
            for item in payload.get("participants", [])
        ]
        if payload["pending_action"] not in {"profile_confirmation", "profile_reconfirmation"}:
            payload["profiles"] = {
                user_id: {
                    "user_id": profile["user_id"],
                    "name": profile["name"],
                    "participation_mode": profile["participation_mode"],
                    "model_profile": profile.get("model_profile"),
                    "model_override": profile.get("model_override"),
                }
                for user_id, profile in payload.get("profiles", {}).items()
            }
        for cycle in payload.get("human_history", []):
            for decision in cycle.get("decisions", []):
                decision["feedback"] = ""
        for decision in payload.get("human_decisions", {}).values():
            decision["feedback"] = ""
        final_result = payload.get("final_result")
        if final_result:
            final_result["unresolved_conflicts"] = [
                "仍有用户未接受" for _ in final_result.get("unresolved_conflicts", [])
            ]
        return payload
