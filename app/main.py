from __future__ import annotations

import logging
import os
from threading import Lock
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException

from .config import load_tools
from .needle_service import NeedleIntentService
from .schemas import CompleteRequest, CompleteResponse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TOOLS_PATH = PROJECT_ROOT / "config" / "tools.json"


def create_app(
    service: NeedleIntentService | Any | None = None,
    tools_path: str | None = None,
) -> FastAPI:
    """Create the API application; instantiate the model lazily on first request."""
    app = FastAPI(
        title="Needle Intent Server",
        version="0.1.0",
        description="Chinese intent recognition service for Java chatbots.",
    )
    app.state.intent_service = service
    app.state.tools_path = tools_path or os.getenv("TOOLS_PATH", str(DEFAULT_TOOLS_PATH))
    app.state.needle_lock = Lock()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/complete", response_model=CompleteResponse)
    def complete(request: CompleteRequest) -> CompleteResponse:
        try:
            # Needle's native engine keeps its active tool catalog globally.
            # Keep construction and inference together to prevent concurrent
            # requests from switching that catalog mid-inference.
            with app.state.needle_lock:
                if request.tools is not None:
                    intent_service = NeedleIntentService(request.tools)
                else:
                    intent_service = app.state.intent_service
                    if intent_service is None:
                        tools = load_tools(app.state.tools_path)
                        intent_service = NeedleIntentService(tools)
                        app.state.intent_service = intent_service
                return CompleteResponse(**intent_service.complete(request.text))
        except ValueError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        except Exception:
            logging.exception("intent recognition failed")
            raise HTTPException(status_code=500, detail="intent recognition failed")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "9000")),
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
    )
