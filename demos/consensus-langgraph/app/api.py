from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from app.agents.model_factory import ModelConfigurationError
from app.api_stream import sse_response
from app.domain.schemas import (
    ConfirmProfilesRequest,
    CreateSessionRequest,
    SubmitHumanDecisionsRequest,
)
from app.graph.service import SessionService


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


def create_app(data_dir: str | Path | None = None) -> FastAPI:
    storage = Path(data_dir) if data_dir else PROJECT_ROOT / "data"
    config_path = PROJECT_ROOT / "config" / "models.yaml"
    if not config_path.exists():
        config_path = PROJECT_ROOT / "config" / "models.example.yaml"
    service = SessionService(storage, config_path)
    app = FastAPI(title="同频点多人共识 API", version="0.2.0")
    app.state.service = service

    @app.middleware("http")
    async def disable_console_cache(request: Request, call_next):
        response = await call_next(request)
        if request.url.path in {"/", "/console"} or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "tongpindian-consensus-langgraph"}

    @app.get("/api/model-profiles")
    def model_profiles():
        return service.registry.public_profiles()

    @app.post("/api/sessions")
    def create_session(request: CreateSessionRequest):
        try:
            return service.create_session(request)
        except ModelConfigurationError as error:
            raise HTTPException(status_code=503, detail=str(error)) from error

    @app.post("/api/sessions/stream")
    def create_session_stream(request: CreateSessionRequest):
        return sse_response(service.create_session_stream(request))

    @app.get("/api/sessions/{session_id}")
    def get_session(session_id: str):
        try:
            return service.get_session(session_id)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="会话不存在") from error

    @app.post("/api/sessions/{session_id}/profiles/confirm")
    def confirm_profiles(session_id: str, request: ConfirmProfilesRequest):
        try:
            return service.confirm_profiles(session_id, request)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="会话不存在") from error
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    @app.post("/api/sessions/{session_id}/profiles/confirm/stream")
    def confirm_profiles_stream(session_id: str, request: ConfirmProfilesRequest):
        try:
            return sse_response(service.confirm_profiles_stream(session_id, request))
        except KeyError as error:
            raise HTTPException(status_code=404, detail="会话不存在") from error

    @app.post("/api/sessions/{session_id}/confirm")
    def submit_decisions(session_id: str, request: SubmitHumanDecisionsRequest):
        try:
            return service.submit_decisions(session_id, request)
        except KeyError as error:
            raise HTTPException(status_code=404, detail="会话不存在") from error

    @app.post("/api/sessions/{session_id}/confirm/stream")
    def submit_decisions_stream(session_id: str, request: SubmitHumanDecisionsRequest):
        try:
            return sse_response(service.submit_decisions_stream(session_id, request))
        except KeyError as error:
            raise HTTPException(status_code=404, detail="会话不存在") from error

    static_dir = PROJECT_ROOT / "app" / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

        @app.get("/console")
        def console():
            return FileResponse(static_dir / "index.html")

        @app.get("/")
        def index():
            return RedirectResponse("/console")

    return app


app = create_app()
