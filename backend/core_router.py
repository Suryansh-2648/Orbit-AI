"""
core_router.py — The Central "Core" Router Agent of Orbit.

Architecture Overview (for system walkthrough):
  1. INTENT CLASSIFICATION:
     Every incoming user request is inspected by the Core Router LLM
     (Groq llama-3.3-70b-versatile) in strict JSON mode. The Core emits:
       {"agent": "knowledge" | "research" | "task", "reason": "<one-sentence rationale>"}
  2. PERSISTENT CONVERSATION RECORDING:
     Before delegating, the Core creates a Conversation row in PostgreSQL so
     that downstream satellites (notably the Research agent's PLAN/ACT/OBSERVE/SYNTHESIZE
     loop) have a valid conversation_id to attach real-time `agent_steps`.
  3. SPECIALIST DELEGATION:
     - "knowledge" -> satellite_knowledge.py (ChromaDB RAG over /knowledge_docs)
     - "research"  -> satellite_research.py  (Multi-step web search + scraping agent)
     - "task"      -> satellite_task.py      (PDF/Markdown export & persistent notes/reminders)
  4. FINAL PERSISTENCE:
     The satellite's response (and optional task tag) is saved to `conversations`,
     and a unified payload is returned to the FastAPI controller.
"""

from typing import Any, Dict, Tuple

from sqlalchemy.orm import Session

from database import Conversation, User
from llm_client import chat_completion, parse_json_response
from satellite_knowledge import get_indexed_filenames, handle_knowledge_query
from satellite_research import handle_research_query
from satellite_task import handle_task_query

VALID_AGENTS = {"knowledge", "research", "task"}

ROUTER_SYSTEM_PROMPT = """You are the Core Router of Orbit, an intelligent multi-agent personal super-assistant.
Your sole responsibility is to classify the user's request and route it to the single best specialist satellite agent.

Available Specialist Satellites:
1. "knowledge"
   - Use for questions that can be answered from the user's local academic & personal knowledge base documents.
   - Currently indexed knowledge base files: {doc_list}
   - Examples: asking about IMRaD structure, APA/MLA/IEEE citations, Big-O complexity, data structures, deadlocks, ACID properties, Pomodoro, Feynman technique, Cornell notes, OR asking questions / summaries / "what's inside" any uploaded PDF or local document.

2. "research"
   - Use for open-ended questions, current/live information, external topics not covered by the local knowledge docs, comparisons, deep dives, or fact-finding that benefits from live web search and synthesis.
   - Examples: "Research the latest advancements in fusion energy", "Compare FastAPI vs Django in 2025", "What are the best open-source vector databases?".

3. "task"
   - Use for explicit productivity actions:
     a) Summarizing past conversations/research and exporting them to a downloadable Markdown + PDF report ("summarize and export", "export report", "generate PDF").
     b) Saving a personal note or reminder ("save a note: ...", "remind me to ...", "note down ...").

Return ONLY a valid JSON object with exactly two keys:
{{
  "agent": "knowledge" | "research" | "task",
  "reason": "Brief 1-sentence explanation of why this specialist was chosen."
}}"""


def classify_request(query: str) -> Tuple[str, str]:
    """
    Ask the Core Router LLM to choose one of {"knowledge", "research", "task"}.
    Includes a deterministic heuristic fallback if the LLM call fails or returns invalid JSON.
    """
    indexed_files = get_indexed_filenames()
    doc_list = ", ".join(indexed_files) if indexed_files else "None loaded"

    try:
        raw = chat_completion(
            messages=[
                {
                    "role": "system",
                    "content": ROUTER_SYSTEM_PROMPT.format(doc_list=doc_list),
                },
                {"role": "user", "content": query},
            ],
            temperature=0.0,
            max_tokens=200,
            json_mode=True,
        )
        parsed = parse_json_response(raw)
        if parsed:
            agent = str(parsed.get("agent", "")).strip().lower()
            reason = str(parsed.get("reason", "")).strip()
            if agent in VALID_AGENTS:
                return agent, reason or f"Classified by Core Router as {agent}."
    except Exception as exc:
        # Fall back to lightweight keyword heuristics so routing stays resilient.
        fallback_agent, fallback_reason = _heuristic_fallback(query)
        return fallback_agent, f"{fallback_reason} (LLM fallback: {exc})"

    return _heuristic_fallback(query)


def _heuristic_fallback(query: str) -> Tuple[str, str]:
    """Deterministic keyword fallback when LLM classification is unavailable."""
    q = query.lower()
    task_triggers = (
        "summarize and export",
        "export",
        "generate pdf",
        "download pdf",
        "save a note",
        "save note",
        "remind me",
        "reminder",
        "take a note",
    )
    if any(trigger in q for trigger in task_triggers):
        return "task", "Matched productivity/export/note action keywords."

    knowledge_triggers = (
        "imrad",
        "apa",
        "mla",
        "ieee",
        "peel",
        "thesis",
        "big-o",
        "big o",
        "acid",
        "deadlock",
        "coffman",
        "pomodoro",
        "feynman",
        "spaced repetition",
        "cornell",
        "knowledge_base",
        "knowledge base",
        "knowledge_docs",
        "uploaded",
        "this pdf",
        "the pdf",
        "my pdf",
        "what's inside",
        "whats inside",
        "what is inside",
        "notes",
    )
    if any(trigger in q for trigger in knowledge_triggers):
        return "knowledge", "Matched local academic or uploaded document keywords."

    return "research", "Defaulted to live web research specialist."


def route_and_execute(db: Session, user: User, query: str) -> Dict[str, Any]:
    """
    Main entry point for Orbit's Core Router:
      1. Classify query -> (agent, reason)
      2. Persist initial Conversation row
      3. Execute specialist satellite
      4. Persist final response & return structured result
    """
    agent_name, reason = classify_request(query)

    # Create the conversation record upfront so satellites can attach AgentStep logs.
    conversation = Conversation(
        user_id=user.id,
        query=query,
        routed_agent=agent_name,
        route_reason=reason,
        response="",
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    steps = []
    export_url = None
    tag = None

    try:
        if agent_name == "knowledge":
            response_text = handle_knowledge_query(query=query, db=db)
        elif agent_name == "research":
            result = handle_research_query(
                db=db,
                conversation_id=conversation.id,
                query=query,
            )
            response_text = result["response"]
            steps = result.get("steps", [])
        else:
            result = handle_task_query(
                db=db,
                user=user,
                query=query,
            )
            response_text = result["response"]
            export_url = result.get("export_url")
            tag = result.get("tag")
    except Exception as exc:
        response_text = (
            f"The `{agent_name}` satellite encountered an error while processing "
            f"your request: {exc}"
        )

    conversation.response = response_text
    if tag:
        conversation.tag = tag
    db.commit()
    db.refresh(conversation)

    return {
        "conversation_id": conversation.id,
        "agent_used": agent_name,
        "reason": reason,
        "response": response_text,
        "tag": conversation.tag,
        "export_url": export_url,
        "steps": steps,
        "created_at": conversation.created_at.isoformat(),
    }
