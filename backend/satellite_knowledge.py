"""
satellite_knowledge.py — Specialist Satellite 1: Knowledge Base RAG Agent.

Responsibilities:
  1. Startup indexing: Scans KNOWLEDGE_DOCS_DIR for .txt, .md, and .pdf files,
     records them in PostgreSQL (`documents` table), chunks text (~500 tokens,
     ~50 token overlap), embeds with `sentence-transformers` (all-MiniLM-L6-v2),
     and persists in ChromaDB.
  2. Live PDF / Document Upload: Extracts text from uploaded PDF/TXT/MD files,
     persists to KNOWLEDGE_DOCS_DIR + PostgreSQL + ChromaDB, and generates an
     immediate summary of what is inside the document.
  3. Query handling: Retrieves top-4 chunks from ChromaDB (or full document context
     when the user asks for an overview/summary of a specific uploaded document)
     and generates a grounded LLM answer.
"""

import io
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import chromadb
from dotenv import load_dotenv
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer
from sqlalchemy.orm import Session

from database import Document, utcnow
from llm_client import chat_completion

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_DOCS_DIR = BACKEND_DIR.parent / "knowledge_docs"
DEFAULT_CHROMA_DIR = BACKEND_DIR / "chroma_db"

KNOWLEDGE_DOCS_DIR = Path(os.getenv("KNOWLEDGE_DOCS_DIR", str(DEFAULT_DOCS_DIR)))
if not KNOWLEDGE_DOCS_DIR.is_absolute():
    KNOWLEDGE_DOCS_DIR = (BACKEND_DIR / KNOWLEDGE_DOCS_DIR).resolve()

CHROMA_PERSIST_DIR = Path(os.getenv("CHROMA_PERSIST_DIR", str(DEFAULT_CHROMA_DIR)))
if not CHROMA_PERSIST_DIR.is_absolute():
    CHROMA_PERSIST_DIR = (BACKEND_DIR / CHROMA_PERSIST_DIR).resolve()

COLLECTION_NAME = "orbit_knowledge_base"
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
CHUNK_SIZE_TOKENS = 500
CHUNK_OVERLAP_TOKENS = 50
SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB

_embedder: Optional[SentenceTransformer] = None
_chroma_client: Optional[chromadb.PersistentClient] = None


def _get_embedder() -> SentenceTransformer:
    """Lazy-load and cache the SentenceTransformer embedding model."""
    global _embedder
    if _embedder is None:
        _embedder = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _embedder


def _get_collection():
    """Return (or create) the persistent ChromaDB collection."""
    global _chroma_client
    if _chroma_client is None:
        CHROMA_PERSIST_DIR.mkdir(parents=True, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(path=str(CHROMA_PERSIST_DIR))
    return _chroma_client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def extract_text_from_pdf(raw_bytes: bytes) -> Tuple[str, int]:
    """Extract readable text and page count from raw PDF bytes using pypdf."""
    reader = PdfReader(io.BytesIO(raw_bytes))
    pages_text: List[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        extracted = (page.extract_text() or "").strip()
        if extracted:
            pages_text.append(f"[Page {idx}]\n{extracted}")
    return "\n\n".join(pages_text).strip(), len(reader.pages)


def _read_document_bytes(filepath: Path) -> Tuple[str, int]:
    """Read text from a .txt, .md, or .pdf file on disk."""
    raw_bytes = filepath.read_bytes()
    if filepath.suffix.lower() == ".pdf":
        return extract_text_from_pdf(raw_bytes)
    return raw_bytes.decode("utf-8", errors="ignore").strip(), 1


def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE_TOKENS,
    overlap: int = CHUNK_OVERLAP_TOKENS,
) -> List[str]:
    """
    Split text into overlapping chunks of approximately `chunk_size` tokens
    with `overlap` tokens shared between consecutive chunks.
    """
    words = text.split()
    if not words:
        return []

    words_per_chunk = max(50, int(chunk_size / 1.3))
    words_overlap = max(10, int(overlap / 1.3))
    step = max(1, words_per_chunk - words_overlap)

    chunks: List[str] = []
    for start in range(0, len(words), step):
        segment = " ".join(words[start : start + words_per_chunk])
        if segment.strip():
            chunks.append(segment)
        if start + words_per_chunk >= len(words):
            break
    return chunks


def _upsert_document_chunks(
    filename: str,
    content: str,
    db: Optional[Session] = None,
) -> int:
    """Sync a single document into PostgreSQL `documents` and ChromaDB."""
    collection = _get_collection()

    if db is not None:
        existing = db.query(Document).filter(Document.filename == filename).first()
        if existing:
            existing.content = content
            existing.added_at = utcnow()
        else:
            db.add(Document(filename=filename, content=content))

    chunks = chunk_text(content)
    if not chunks:
        return 0

    # Remove old chunks for this filename before upserting updated chunks.
    try:
        collection.delete(where={"filename": filename})
    except Exception:
        pass

    embedder = _get_embedder()
    ids = [f"{filename}::chunk_{idx}" for idx in range(len(chunks))]
    metadatas = [{"filename": filename, "chunk_index": idx} for idx in range(len(chunks))]
    embeddings = embedder.encode(chunks, normalize_embeddings=True).tolist()

    collection.upsert(
        ids=ids,
        documents=chunks,
        metadatas=metadatas,
        embeddings=embeddings,
    )
    return len(chunks)


def index_knowledge_base(db: Optional[Session] = None) -> int:
    """
    Load all .txt, .md, and .pdf files from KNOWLEDGE_DOCS_DIR, sync them to
    PostgreSQL `documents`, and embed their chunks into ChromaDB.
    """
    collection = _get_collection()

    if not KNOWLEDGE_DOCS_DIR.exists():
        KNOWLEDGE_DOCS_DIR.mkdir(parents=True, exist_ok=True)
        return collection.count()

    doc_files = sorted(
        p for p in KNOWLEDGE_DOCS_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    if not doc_files:
        return collection.count()

    for filepath in doc_files:
        try:
            content, _ = _read_document_bytes(filepath)
        except Exception as exc:
            print(f"[Orbit KB] Skipping {filepath.name}: {exc}")
            continue
        if content:
            _upsert_document_chunks(filepath.name, content, db=db)

    if db is not None:
        db.commit()

    return collection.count()


def ingest_uploaded_file(
    db: Session,
    filename: str,
    raw_bytes: bytes,
) -> Dict[str, Any]:
    """
    Save an uploaded PDF/TXT/MD file into KNOWLEDGE_DOCS_DIR, index it into
    PostgreSQL + ChromaDB, and generate an instant summary of what's inside.
    """
    safe_name = Path(filename or "").name.strip()
    if not safe_name:
        raise ValueError("Missing filename.")

    ext = Path(safe_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported file type. Please upload a .pdf, .txt, or .md file.")

    if len(raw_bytes) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("File is too large (max 15 MB).")

    if ext == ".pdf":
        content, page_count = extract_text_from_pdf(raw_bytes)
    else:
        content = raw_bytes.decode("utf-8", errors="ignore").strip()
        page_count = 1

    if not content or len(content.strip()) < 10:
        raise ValueError(
            "Could not extract readable text from this file. "
            "(If it's a scanned image-only PDF, try a text-based PDF.)"
        )

    KNOWLEDGE_DOCS_DIR.mkdir(parents=True, exist_ok=True)
    target_path = KNOWLEDGE_DOCS_DIR / safe_name
    target_path.write_bytes(raw_bytes)

    chunks_indexed = _upsert_document_chunks(safe_name, content, db=db)
    db.commit()

    # Generate an immediate, plain-English summary of what's inside the file.
    preview_excerpt = content[:10000]
    summary_prompt = (
        f"A user just uploaded a document named `{safe_name}` ({page_count} page(s)).\n"
        f"Summarize clearly what is inside it:\n"
        f"1. **Overview**: 1-2 sentences on what this document is about.\n"
        f"2. **Main Topics / Sections**: 3-6 concise bullet points.\n"
        f"3. **Suggested Questions**: 2 quick questions the user can ask Orbit about this document.\n\n"
        f"Document Content:\n{preview_excerpt}"
    )

    summary = chat_completion(
        messages=[
            {
                "role": "system",
                "content": "You are Orbit's Knowledge Satellite. Summarize uploaded documents accurately from the provided text only.",
            },
            {"role": "user", "content": summary_prompt},
        ],
        temperature=0.2,
        max_tokens=900,
    )

    formatted_response = (
        f"Uploaded and indexed **`{safe_name}`** "
        f"({page_count} page{'s' if page_count != 1 else ''}, {chunks_indexed} searchable chunks).\n\n"
        f"{summary}\n\n"
        f"**Source:** `{safe_name}`"
    )

    return {
        "filename": safe_name,
        "pages": page_count,
        "chunks_indexed": chunks_indexed,
        "summary": formatted_response,
    }


def get_indexed_filenames() -> List[str]:
    """Return unique filenames currently stored in ChromaDB, or scan folder."""
    try:
        collection = _get_collection()
        if collection.count() > 0:
            data = collection.get(include=["metadatas"])
            names = sorted(
                {
                    m["filename"]
                    for m in (data.get("metadatas") or [])
                    if isinstance(m, dict) and "filename" in m
                }
            )
            if names:
                return names
    except Exception:
        pass

    if KNOWLEDGE_DOCS_DIR.exists():
        return sorted(
            p.name
            for p in KNOWLEDGE_DOCS_DIR.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
        )
    return []


def _find_requested_document(query: str, db: Optional[Session]) -> Optional[Document]:
    """
    If the user asks to summarize or inspect what's inside an uploaded/local
    document, resolve the matching Document (or latest uploaded one).
    """
    if db is None:
        return None

    docs = db.query(Document).order_by(Document.added_at.desc()).all()
    if not docs:
        return None

    q_lower = query.lower()
    for doc in docs:
        stem = Path(doc.filename).stem.lower()
        if doc.filename.lower() in q_lower or (len(stem) >= 3 and stem in q_lower):
            return doc

    overview_phrases = (
        "what's inside",
        "whats inside",
        "what is inside",
        "summarize the pdf",
        "summarize my pdf",
        "summarize this pdf",
        "summarize the document",
        "summarize uploaded",
        "uploaded pdf",
        "uploaded file",
        "uploaded document",
        "this pdf",
        "the pdf",
    )
    if any(phrase in q_lower for phrase in overview_phrases):
        return docs[0]

    return None


def handle_knowledge_query(query: str, db: Optional[Session] = None) -> str:
    """
    Answer a user question grounded strictly in retrieved ChromaDB chunks
    (or full document preview when summarizing/inspecting an uploaded file).
    """
    collection = _get_collection()
    total_chunks = collection.count()

    if total_chunks == 0:
        return (
            "No knowledge base loaded. Please upload a PDF/TXT/MD file using the "
            "paperclip button below or add files to `knowledge_docs/`."
        )

    # Check if user is asking for an overview/summary of a specific or recently uploaded doc.
    matched_doc = _find_requested_document(query, db)
    if matched_doc is not None and any(
        kw in query.lower()
        for kw in ("summarize", "summary", "inside", "overview", "about", "explain", "tell me")
    ):
        excerpt = matched_doc.content[:11000]
        answer = chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are Orbit's Knowledge Satellite (RAG Specialist). "
                        "Answer the user's request clearly and accurately using ONLY the document "
                        "content provided below. Cite the filename inline."
                    ),
                },
                {
                    "role": "user",
                    "content": f"[Document: {matched_doc.filename}]\n{excerpt}\n\nUser Question: {query}",
                },
            ],
            temperature=0.2,
            max_tokens=1500,
        )
        return f"{answer}\n\n**Sources:** `{matched_doc.filename}`"

    embedder = _get_embedder()
    query_embedding = embedder.encode([query], normalize_embeddings=True).tolist()

    top_k = min(4, total_chunks)
    results = collection.query(
        query_embeddings=query_embedding,
        n_results=top_k,
        include=["documents", "metadatas", "distances"],
    )

    docs = (results.get("documents") or [[]])[0]
    metadatas = (results.get("metadatas") or [[]])[0]

    if not docs:
        return (
            "No knowledge base loaded or no matching passages were found in the "
            "indexed documents."
        )

    context_blocks = []
    sources = []
    for i, (doc_text, meta) in enumerate(zip(docs, metadatas), start=1):
        fname = (meta or {}).get("filename", "unknown_document")
        if fname not in sources:
            sources.append(fname)
        context_blocks.append(f"[Excerpt {i} — Source: {fname}]\n{doc_text}")

    context_str = "\n\n".join(context_blocks)

    system_prompt = (
        "You are Orbit's Knowledge Satellite (RAG Specialist). "
        "Answer the user's question accurately and concisely using ONLY the retrieved "
        "knowledge base excerpts below. Cite the source filenames inline (e.g., `[filename]`). "
        "If the excerpts do not contain enough information to fully answer the question, "
        "state clearly what is missing rather than inventing facts."
    )

    user_prompt = (
        f"Retrieved Knowledge Base Context:\n{context_str}\n\n"
        f"User Question: {query}"
    )

    answer = chat_completion(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.2,
        max_tokens=1500,
    )

    source_footer = "\n\n**Sources:** " + ", ".join(f"`{s}`" for s in sources)
    return f"{answer}{source_footer}"
