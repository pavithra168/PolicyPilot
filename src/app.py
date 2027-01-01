import os
import time
from pathlib import Path
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from starlette.middleware.sessions import SessionMiddleware

from src.auth import check_login, load_users
from src.guardrails import run_input_guardrails, mask_pii
from src.retrieve import hybrid_search_and_rerank
from src.llm import NOT_FOUND, generate_answer

app = FastAPI(
    title="PolicyPilot — Enterprise RAG Assistant",
    description="Hybrid Search (BM25 + Vectors) + Reranking + RBAC + PII/Prompt-Injection Guardrails",
    version="1.0.0",
)

load_dotenv()
SECRET_KEY = os.getenv("SECRET_KEY", "")
if len(SECRET_KEY) < 32:
    raise RuntimeError("Set SECRET_KEY (32+ characters) in .env")

app.add_middleware(
    SessionMiddleware,
    secret_key=SECRET_KEY,
    max_age=8 * 60 * 60,
    same_site="lax",
    https_only=os.getenv("HTTPS_ONLY", "false").lower() == "true",
)


def current_user(request: Request) -> dict:
    """Read the username from the signed cookie; look up the role on the server."""
    username = request.session.get("user")
    user = load_users().get(username) if username else None
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in.")
    return {"username": username, "role": user["role"]}


class LoginRequest(BaseModel):
    username: str
    password: str


class ChatRequest(BaseModel):
    query: str


class Citation(BaseModel):
    doc_id: str
    page: int
    rerank_score: float
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation]
    masked_query: str
    latency_ms: float


CHAT_HTML = (Path(__file__).parent / "ui.html").read_text(encoding="utf-8")


@app.get("/", response_class=HTMLResponse)
def home():
    return CHAT_HTML


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "PolicyPilot API"}


@app.post("/login")
def login(body: LoginRequest, request: Request):
    if not check_login(body.username, body.password):
        raise HTTPException(status_code=401, detail="Wrong username or password.")
    request.session["user"] = body.username
    return current_user(request)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@app.get("/me")
def me(user: dict = Depends(current_user)):
    return user


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, user: dict = Depends(current_user)):
    start = time.perf_counter()

    # 1. Front Door: Input Guardrails
    guard_result = run_input_guardrails(request.query)
    if not guard_result["allowed"]:
        raise HTTPException(status_code=400, detail=guard_result["reason"])

    clean_query = guard_result["clean_text"]

    # 2. RBAC Filter -> Hybrid Search -> Reranker (Top 5)
    top_chunks = hybrid_search_and_rerank(
        query=clean_query,
        user_role=user["role"],
        top_k_final=5,
    )

    # 3. Generate Answer
    try:
        raw_answer = generate_answer(clean_query, top_chunks)
    except (OSError, KeyError, ValueError):
        raise HTTPException(status_code=503, detail="The answer model isn't available. Check that Ollama is running.")
    if raw_answer == NOT_FOUND:
        top_chunks = []

    # 4. Exit Door: Output Guardrail
    safe_answer = mask_pii(raw_answer)

    citations = [
        Citation(
            doc_id=c["doc_id"],
            page=c["page"],
            rerank_score=round(c["rerank_score"], 3),
            snippet=mask_pii(c["text"]),
        )
        for c in top_chunks
    ]

    latency_ms = round((time.perf_counter() - start) * 1000, 1)

    return ChatResponse(
        answer=safe_answer,
        citations=citations,
        masked_query=clean_query,
        latency_ms=latency_ms,
    )