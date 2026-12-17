"""
main.py — FastAPI entrypoint for the Orbit multi-agent platform.

Endpoints:
  - GET  /health              — Service & ChromaDB readiness check
  - POST /signup              — Register user, return JWT
  - POST /login               — Authenticate user, return JWT
  - POST /chat                — Protected: route query through Core Router -> Satellite
  - GET  /history             — Protected: retrieve user's persistent conversation history
  - GET  /exports/{filename}  — Download generated PDF / Markdown exports
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import (
    AuthRequest,
    TokenResponse,
    authenticate_user,
    get_current_user,
    register_user,
)
from core_router import route_and_execute
from database import Conversation, SessionLocal, User, get_db, init_db
from satellite_knowledge import (
    get_indexed_filenames,
    index_knowledge_base,
    ingest_uploaded_file,
)
from satellite_task import EXPORTS_DIR, ensure_exports_dir

load_dotenv()

FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize PostgreSQL schema, exports folder, and ChromaDB embeddings on startup."""
    init_db()
    ensure_exports_dir()
    db = SessionLocal()
    try:
        chunk_count = index_knowledge_base(db=db)
        print(f"[Orbit Startup] Indexed {chunk_count} chunks from knowledge_docs.")
    except Exception as exc:
        print(f"[Orbit Startup] Warning while indexing knowledge_docs: {exc}")
    finally:
        db.close()
    yield


app = FastAPI(
    title="Orbit API",
    description=(
        "One core. Many agents. Orbit routes every request to the specialist "
        "best suited to handle it."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

allowed_origins = list(
    {
        FRONTEND_ORIGIN,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    }
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4000)


class AgentStepOut(BaseModel):
    step_type: str
    content: str
    timestamp: str


class ChatResponse(BaseModel):
    agent_used: str
    response: str
    reason: Optional[str] = None
    conversation_id: Optional[int] = None
    tag: Optional[str] = None
    export_url: Optional[str] = None
    steps: List[AgentStepOut] = []
    created_at: Optional[str] = None


class UploadResponse(BaseModel):
    filename: str
    pages: int
    chunks_indexed: int
    summary: str
    conversation_id: int
    indexed_documents: List[str]


class HistoryItemOut(BaseModel):
    id: int
    query: str
    routed_agent: str
    route_reason: Optional[str] = None
    tag: Optional[str] = None
    response: str
    created_at: str
    steps: List[AgentStepOut] = []


@app.get("/health")
def health_check():
    """Health and knowledge base status endpoint."""
    return {
        "status": "ok",
        "service": "Orbit Core API",
        "indexed_documents": get_indexed_filenames(),
    }


@app.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: AuthRequest, db: Session = Depends(get_db)):
    """Register a new user and return an access token."""
    return register_user(db, payload.username, payload.password)


@app.post("/login", response_model=TokenResponse)
def login(payload: AuthRequest, db: Session = Depends(get_db)):
    """Authenticate an existing user and return an access token."""
    return authenticate_user(db, payload.username, payload.password)


@app.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Route the authenticated user's query through the Core Router to a specialist."""
    result = route_and_execute(db=db, user=current_user, query=payload.query.strip())
    return ChatResponse(**result)


@app.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a PDF/TXT/MD file into the Knowledge Satellite and summarize its contents."""
    raw_bytes = await file.read()
    try:
        result = ingest_uploaded_file(
            db=db,
            filename=file.filename or "document.pdf",
            raw_bytes=raw_bytes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    conv = Conversation(
        user_id=current_user.id,
        query=f"Uploaded document: {result['filename']}",
        routed_agent="knowledge",
        route_reason="User uploaded a document to the Knowledge Satellite for indexing & summary.",
        tag="upload",
        response=result["summary"],
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)

    return UploadResponse(
        filename=result["filename"],
        pages=result["pages"],
        chunks_indexed=result["chunks_indexed"],
        summary=result["summary"],
        conversation_id=conv.id,
        indexed_documents=get_indexed_filenames(),
    )


@app.get("/history", response_model=List[HistoryItemOut])
def history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return past conversations (and any research steps) for the logged-in user."""
    records = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.created_at.desc())
        .limit(50)
        .all()
    )

    items: List[HistoryItemOut] = []
    for conv in records:
        items.append(
            HistoryItemOut(
                id=conv.id,
                query=conv.query,
                routed_agent=conv.routed_agent,
                route_reason=conv.route_reason,
                tag=conv.tag,
                response=conv.response,
                created_at=conv.created_at.isoformat(),
                steps=[
                    AgentStepOut(
                        step_type=s.step_type,
                        content=s.content,
                        timestamp=s.timestamp.isoformat(),
                    )
                    for s in conv.steps
                ],
            )
        )
    return items


@app.get("/exports/{filename}")
def download_export(filename: str):
    """Serve generated PDF or Markdown files safely from the exports directory."""
    safe_name = Path(filename).name
    if safe_name != filename or Path(safe_name).suffix.lower() not in {".pdf", ".md"}:
        raise HTTPException(status_code=400, detail="Invalid export filename.")

    file_path = (EXPORTS_DIR / safe_name).resolve()
    if not str(file_path).startswith(str(EXPORTS_DIR.resolve())) or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Export file not found.")

    media_type = "application/pdf" if file_path.suffix.lower() == ".pdf" else "text/markdown"
    return FileResponse(path=str(file_path), filename=safe_name, media_type=media_type)
