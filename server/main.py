"""FastAPI API + Chat UI for INDmoney FactDesk (Phase 8/9)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.pipeline import answer_query

PROJECT_ROOT = Path(__file__).resolve().parent.parent

app = FastAPI(title="INDmoney FactDesk API", version="1.0")

# Serve only UI asset folders (never expose .env or data/index internals).
if (PROJECT_ROOT / "css").exists():
    app.mount("/css", StaticFiles(directory=PROJECT_ROOT / "css"), name="css")
if (PROJECT_ROOT / "js").exists():
    app.mount("/js", StaticFiles(directory=PROJECT_ROOT / "js"), name="js")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(PROJECT_ROOT / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/ask")
def ask(request: AskRequest) -> dict:
    result = answer_query(request.question)
    return {
        "answer": result.text,
        "source_url": result.source_url or None,
        "source_label": result.source_label or None,
        "last_updated": result.last_updated or None,
        "evidence": result.evidence,
        "type": result.kind,  # answer|refusal|clarify|block|not_found|error
    }
