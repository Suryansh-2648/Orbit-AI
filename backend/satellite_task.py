"""
satellite_task.py — Specialist Satellite 3: Productivity & Export Agent.

Supported workflows:
  1. "summarize and export"
     - Summarizes the user's recent conversation history (or specific requested topic)
       via Groq LLM into clean Markdown.
     - Saves both a `.md` file and a formatted `.pdf` file (using markdown2 + fpdf2)
       inside `/exports`.
     - Returns a confirmation message with downloadable URLs (`/exports/<filename>.pdf`).
  2. "save a note / reminder"
     - Extracts and cleans the note/reminder text, tags the conversation entry as
       `note` or `reminder` in PostgreSQL, and confirms persistence.
"""

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import markdown2
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from fpdf import FPDF
from sqlalchemy.orm import Session

from database import Conversation, User
from llm_client import chat_completion

load_dotenv()

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_EXPORTS_DIR = BACKEND_DIR / "exports"

EXPORTS_DIR = Path(os.getenv("EXPORTS_DIR", str(DEFAULT_EXPORTS_DIR)))
if not EXPORTS_DIR.is_absolute():
    EXPORTS_DIR = (BACKEND_DIR / EXPORTS_DIR).resolve()


def ensure_exports_dir() -> Path:
    """Create the exports directory if it does not exist."""
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
    return EXPORTS_DIR


def _latin1_safe(text: str) -> str:
    """Normalize common Unicode punctuation so built-in FPDF core fonts render cleanly."""
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u2026": "...",
        "\u00a0": " ",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _pdf_write_block(pdf: FPDF, line_height: float, text: str) -> None:
    """Reset X to left margin and render a full-width wrapped text block safely."""
    pdf.set_x(pdf.l_margin)
    safe_text = _latin1_safe(text)
    try:
        pdf.multi_cell(
            w=pdf.epw,
            h=line_height,
            text=safe_text,
            new_x="LMARGIN",
            new_y="NEXT",
        )
    except Exception:
        # Fallback to character wrapping for ultra-long unbroken tokens/URLs.
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            w=pdf.epw,
            h=line_height,
            text=safe_text,
            new_x="LMARGIN",
            new_y="NEXT",
            wrapmode="CHAR",
        )


def _write_markdown_and_pdf(
    markdown_body: str,
    username: str,
    stem: str,
) -> Dict[str, str]:
    """Save Markdown and render a structured PDF via markdown2 + fpdf2."""
    ensure_exports_dir()
    md_filename = f"{stem}.md"
    pdf_filename = f"{stem}.pdf"

    md_path = EXPORTS_DIR / md_filename
    pdf_path = EXPORTS_DIR / pdf_filename

    md_path.write_text(markdown_body, encoding="utf-8")

    # Convert Markdown -> HTML via markdown2, then render structured blocks in fpdf2.
    html = markdown2.markdown(markdown_body)
    soup = BeautifulSoup(html, "html.parser")

    pdf = FPDF()
    pdf.set_margins(left=15, top=15, right=15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Header Banner
    pdf.set_font("Helvetica", "B", 16)
    _pdf_write_block(pdf, 9, "Orbit Assistant - Exported Summary Report")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 110, 130)
    timestamp_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    _pdf_write_block(pdf, 6, f"User: {username}  |  Generated: {timestamp_str}")
    pdf.ln(4)
    pdf.set_text_color(20, 20, 30)

    elements = soup.find_all(["h1", "h2", "h3", "p", "li"])
    if not elements:
        pdf.set_font("Helvetica", "", 11)
        _pdf_write_block(pdf, 6, markdown_body)
    else:
        for el in elements:
            if el.name == "p" and el.parent and el.parent.name == "li":
                continue
            text = el.get_text(" ", strip=True)
            if not text:
                continue
            if el.name == "h1":
                pdf.ln(3)
                pdf.set_font("Helvetica", "B", 14)
                _pdf_write_block(pdf, 7, text)
                pdf.ln(1)
            elif el.name == "h2":
                pdf.ln(2)
                pdf.set_font("Helvetica", "B", 12)
                _pdf_write_block(pdf, 6.5, text)
                pdf.ln(1)
            elif el.name == "h3":
                pdf.ln(1)
                pdf.set_font("Helvetica", "B", 11)
                _pdf_write_block(pdf, 6, text)
            elif el.name == "li":
                pdf.set_font("Helvetica", "", 10.5)
                _pdf_write_block(pdf, 5.5, f"  - {text}")
            else:
                pdf.set_font("Helvetica", "", 10.5)
                _pdf_write_block(pdf, 5.5, text)
                pdf.ln(1.5)

    pdf.output(str(pdf_path))
    return {"md_filename": md_filename, "pdf_filename": pdf_filename}


def _handle_summarize_and_export(db: Session, user: User, query: str) -> Dict[str, Any]:
    """Summarize recent user activity/conversations and export Markdown + PDF."""
    recent_convs: List[Conversation] = (
        db.query(Conversation)
        .filter(
            Conversation.user_id == user.id,
            Conversation.response != "",
        )
        .order_by(Conversation.created_at.desc())
        .limit(10)
        .all()
    )

    if recent_convs:
        history_text = "\n\n".join(
            f"[{c.created_at.strftime('%Y-%m-%d %H:%M')}] ({c.routed_agent.upper()}"
            + (f" | tag={c.tag}" if c.tag else "")
            + f")\nUser: {c.query}\nAssistant: {c.response[:1200]}"
            for c in reversed(recent_convs)
        )
    else:
        history_text = "No prior conversation history exists yet for this user."

    prompt = (
        f"The user requested: \"{query}\"\n\n"
        f"Recent Orbit Session History:\n{history_text}\n\n"
        f"Generate a clean, well-structured Markdown report summarizing the key insights, "
        f"notes, and findings from the history above (and addressing any specific focus in "
        f"the user's request). Include headings (# Title, ## Executive Summary, ## Key Takeaways, "
        f"## Action Items & Notes)."
    )

    markdown_report = chat_completion(
        messages=[
            {
                "role": "system",
                "content": "You are Orbit's Task & Export Specialist. Output clean Markdown.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.25,
        max_tokens=1800,
    )

    timestamp_slug = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    safe_user = re.sub(r"[^a-zA-Z0-9_-]", "", user.username) or "user"
    stem = f"orbit_report_{safe_user}_{timestamp_slug}"

    files = _write_markdown_and_pdf(markdown_report, user.username, stem)
    pdf_url = f"/exports/{files['pdf_filename']}"
    md_url = f"/exports/{files['md_filename']}"

    response_msg = (
        f"Your summary report has been generated and exported in both **PDF** and **Markdown** formats.\n\n"
        f"- **PDF Download:** [{files['pdf_filename']}]({pdf_url})\n"
        f"- **Markdown Download:** [{files['md_filename']}]({md_url})\n\n"
        f"---\n\n{markdown_report}"
    )

    return {
        "response": response_msg,
        "export_url": pdf_url,
        "tag": "export",
    }


def _handle_save_note_or_reminder(db: Session, user: User, query: str) -> Dict[str, Any]:
    """Store a user note or reminder as a tagged conversation entry."""
    lowered = query.lower()
    tag = "reminder" if "remind" in lowered else "note"

    # Extract concise clean item for display while keeping full context.
    cleaned_item = re.sub(
        r"^(please\s+)?(save\s+(a\s+)?note|take\s+(a\s+)?note|note\s+down|remind\s+me(\s+to)?|add\s+(a\s+)?reminder)\s*[:,-]?\s*",
        "",
        query.strip(),
        flags=re.IGNORECASE,
    ).strip() or query.strip()

    saved_count = (
        db.query(Conversation)
        .filter(
            Conversation.user_id == user.id,
            Conversation.tag.in_(["note", "reminder"]),
        )
        .count()
    )

    response_msg = (
        f"Saved as a **{tag}** in your persistent Orbit memory.\n\n"
        f"- **Tag:** `{tag}`\n"
        f"- **Content:** {cleaned_item}\n"
        f"- **Total Saved Notes & Reminders:** {saved_count + 1}"
    )

    return {
        "response": response_msg,
        "export_url": None,
        "tag": tag,
    }


def _handle_list_notes(db: Session, user: User) -> Dict[str, Any]:
    """Retrieve all saved notes and reminders for the user."""
    items = (
        db.query(Conversation)
        .filter(
            Conversation.user_id == user.id,
            Conversation.tag.in_(["note", "reminder"]),
        )
        .order_by(Conversation.created_at.desc())
        .all()
    )
    if not items:
        return {
            "response": "You don't have any saved notes or reminders yet. Try saying: `Save a note: Review Big-O lecture slides before Friday.`",
            "export_url": None,
            "tag": "task",
        }

    lines = [
        f"- **[{item.tag.upper()}]** ({item.created_at.strftime('%Y-%m-%d %H:%M')}): {item.query}"
        for item in items
    ]
    return {
        "response": "Here are your saved notes and reminders:\n\n" + "\n".join(lines),
        "export_url": None,
        "tag": "task",
    }


def handle_task_query(db: Session, user: User, query: str) -> Dict[str, Any]:
    """Dispatch task request to export, note/reminder persistence, or note listing."""
    q = query.lower()

    if any(k in q for k in ("export", "pdf", "markdown", "summarize and export", "generate report")):
        return _handle_summarize_and_export(db, user, query)

    if any(k in q for k in ("list notes", "show notes", "my notes", "my reminders", "show reminders")):
        return _handle_list_notes(db, user)

    if any(k in q for k in ("note", "remind", "reminder", "remember")):
        return _handle_save_note_or_reminder(db, user, query)

    # Default productivity fallback: summarize & export if user asked to summarize, else save as note.
    if "summarize" in q or "summary" in q:
        return _handle_summarize_and_export(db, user, query)

    return _handle_save_note_or_reminder(db, user, query)
