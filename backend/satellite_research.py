"""
satellite_research.py — Specialist Satellite 2: Autonomous Web Research Agent.

Agentic Loop (every step logged to PostgreSQL `agent_steps`):
  1. PLAN       — Decompose the user's topic into 3-5 focused web search sub-questions.
  2. ACT        — Execute DuckDuckGo search + scrape top 2-3 URLs per sub-question
                  using requests + BeautifulSoup4 (gracefully falling back to snippets).
  3. OBSERVE    — Summarize gathered evidence and evaluate sufficiency. If coverage
                  is insufficient, generate refined queries and retry up to 2 times.
  4. SYNTHESIZE — Produce a structured Markdown report with:
                    - Introduction
                    - Findings
                    - Conclusion
                    - Sources
"""

from typing import Any, Dict, List
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from duckduckgo_search import DDGS
from sqlalchemy.orm import Session

from database import AgentStep
from llm_client import chat_completion, parse_json_response

MAX_RETRIES = 2
REQUEST_TIMEOUT_SEC = 6
MAX_SCRAPE_CHARS = 1800


def _log_step(
    db: Session,
    conversation_id: int,
    step_type: str,
    content: str,
    collected_steps: List[Dict[str, str]],
) -> None:
    """Persist an agent execution step to PostgreSQL `agent_steps`."""
    step = AgentStep(
        conversation_id=conversation_id,
        step_type=step_type,
        content=content,
    )
    db.add(step)
    db.commit()
    db.refresh(step)
    collected_steps.append(
        {
            "step_type": step.step_type,
            "content": step.content,
            "timestamp": step.timestamp.isoformat(),
        }
    )


def _plan_subquestions(query: str, prior_feedback: str = "") -> List[str]:
    """Use the LLM to generate 3-5 targeted search sub-questions."""
    feedback_note = (
        f"\nPrevious search gaps to address:\n{prior_feedback}"
        if prior_feedback
        else ""
    )
    prompt = (
        f"Break the following research request into 3 to 4 focused, searchable "
        f"web sub-questions. Return ONLY JSON: {{\"sub_questions\": [\"...\", ...]}}.\n\n"
        f"Research Query: {query}{feedback_note}"
    )

    raw = chat_completion(
        messages=[
            {
                "role": "system",
                "content": "You are a research planner. Output valid JSON only.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.2,
        max_tokens=400,
        json_mode=True,
    )
    parsed = parse_json_response(raw)
    if parsed and isinstance(parsed.get("sub_questions"), list):
        questions = [str(q).strip() for q in parsed["sub_questions"] if str(q).strip()]
        if questions:
            return questions[:5]

    return [query, f"{query} key findings", f"{query} overview analysis"]


def _scrape_url(url: str) -> str:
    """Fetch and extract clean paragraph text from a web page via BeautifulSoup4."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        return ""

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        )
    }
    resp = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT_SEC)
    resp.raise_for_status()

    content_type = resp.headers.get("Content-Type", "").lower()
    if "html" not in content_type and "text" not in content_type:
        return ""

    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()

    paragraphs = [
        p.get_text(" ", strip=True)
        for p in soup.find_all(["p", "li", "h2", "h3"])
    ]
    joined = " ".join(p for p in paragraphs if len(p) > 30)
    return joined[:MAX_SCRAPE_CHARS].strip()


def _search_and_scrape(sub_questions: List[str]) -> List[Dict[str, str]]:
    """Run DuckDuckGo search for each sub-question and scrape top 2-3 results."""
    evidence: List[Dict[str, str]] = []
    seen_urls = set()

    for sub_q in sub_questions:
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(sub_q, max_results=3))
        except Exception as exc:
            evidence.append(
                {
                    "sub_question": sub_q,
                    "title": "Search Error",
                    "url": "",
                    "excerpt": f"DuckDuckGo search error: {exc}",
                }
            )
            continue

        for item in results[:3]:
            url = item.get("href") or item.get("link") or ""
            title = item.get("title") or "Untitled Source"
            snippet = item.get("body") or item.get("snippet") or ""

            if url and url in seen_urls:
                continue
            if url:
                seen_urls.add(url)

            scraped_text = ""
            if url:
                try:
                    scraped_text = _scrape_url(url)
                except Exception:
                    scraped_text = ""

            combined_excerpt = scraped_text if len(scraped_text) > 120 else snippet
            if combined_excerpt:
                evidence.append(
                    {
                        "sub_question": sub_q,
                        "title": title,
                        "url": url,
                        "excerpt": combined_excerpt,
                    }
                )

    return evidence


def _observe_evidence(
    query: str,
    evidence: List[Dict[str, str]],
    attempt: int,
) -> Dict[str, Any]:
    """Summarize collected evidence and decide whether another search iteration is needed."""
    if not evidence:
        return {
            "sufficient": False,
            "summary": "No web results could be retrieved in this iteration.",
            "gaps": "Broaden or rephrase search terms.",
        }

    formatted = "\n\n".join(
        f"- [{e['title']}]({e['url']}) (Sub-Q: {e['sub_question']}): {e['excerpt'][:600]}"
        for e in evidence[:10]
    )

    prompt = (
        f"You are evaluating web research evidence for the query: \"{query}\".\n"
        f"Current iteration: {attempt + 1} (max retries: {MAX_RETRIES}).\n\n"
        f"Collected Evidence:\n{formatted}\n\n"
        f"Return ONLY JSON:\n"
        f"{{\n"
        f"  \"sufficient\": true or false,\n"
        f"  \"summary\": \"2-3 sentence synthesis of what we learned so far\",\n"
        f"  \"gaps\": \"What is still missing if sufficient is false, else empty string\"\n"
        f"}}"
    )

    raw = chat_completion(
        messages=[
            {
                "role": "system",
                "content": "You are a rigorous research critic. Output valid JSON only.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.1,
        max_tokens=450,
        json_mode=True,
    )
    parsed = parse_json_response(raw)
    if parsed:
        return {
            "sufficient": bool(parsed.get("sufficient", True)),
            "summary": str(parsed.get("summary", "Evidence summarized.")),
            "gaps": str(parsed.get("gaps", "")),
        }

    return {
        "sufficient": len(evidence) >= 3,
        "summary": f"Gathered {len(evidence)} web excerpts across sub-questions.",
        "gaps": "" if len(evidence) >= 3 else "Need additional independent sources.",
    }


def _synthesize_report(
    query: str,
    evidence: List[Dict[str, str]],
    observations: List[str],
) -> str:
    """Synthesize final structured Markdown report with Introduction, Findings, Conclusion, Sources."""
    sources_list = []
    evidence_blocks = []
    for idx, item in enumerate(evidence[:14], start=1):
        url = item.get("url", "")
        title = item.get("title", "Source")
        if url:
            sources_list.append(f"{idx}. [{title}]({url})")
        evidence_blocks.append(
            f"[{idx}] {title} ({url})\nSub-question: {item['sub_question']}\nContent: {item['excerpt']}"
        )

    evidence_text = "\n\n".join(evidence_blocks) if evidence_blocks else "No live web sources retrieved."
    obs_text = "\n".join(f"- {o}" for o in observations)

    prompt = (
        f"Write a thorough, well-structured research report answering:\n\"{query}\"\n\n"
        f"Key Observations:\n{obs_text}\n\n"
        f"Retrieved Web Evidence:\n{evidence_text}\n\n"
        f"Formatting requirements:\n"
        f"Use exact Markdown headings:\n"
        f"## Introduction\n"
        f"## Findings\n"
        f"## Conclusion\n"
        f"## Sources\n\n"
        f"Cite source numbers like [1], [2] inline in Findings, and list the actual URLs under ## Sources."
    )

    report = chat_completion(
        messages=[
            {
                "role": "system",
                "content": (
                    "You are Orbit's Research Specialist. Synthesize verified web evidence "
                    "into an executive-quality structured Markdown report."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=2048,
    )

    if "## Sources" not in report and sources_list:
        report += "\n\n## Sources\n" + "\n".join(sources_list)

    return report


def handle_research_query(
    db: Session,
    conversation_id: int,
    query: str,
) -> Dict[str, Any]:
    """
    Execute the full PLAN -> ACT -> OBSERVE (up to 2 retries) -> SYNTHESIZE
    research pipeline and log every phase to `agent_steps`.
    """
    collected_steps: List[Dict[str, str]] = []
    all_evidence: List[Dict[str, str]] = []
    observations: List[str] = []
    prior_feedback = ""

    for attempt in range(MAX_RETRIES + 1):
        # 1. PLAN
        sub_questions = _plan_subquestions(query, prior_feedback=prior_feedback)
        plan_text = (
            f"Iteration {attempt + 1}: Generated {len(sub_questions)} sub-questions:\n"
            + "\n".join(f"- {q}" for q in sub_questions)
        )
        _log_step(db, conversation_id, "PLAN", plan_text, collected_steps)

        # 2. ACT
        batch_evidence = _search_and_scrape(sub_questions)
        all_evidence.extend(batch_evidence)
        urls_preview = [e["url"] for e in batch_evidence if e.get("url")][:6]
        act_text = (
            f"Iteration {attempt + 1}: Searched DuckDuckGo across {len(sub_questions)} "
            f"sub-questions and extracted {len(batch_evidence)} evidence items."
            + (
                "\nSample URLs:\n" + "\n".join(f"- {u}" for u in urls_preview)
                if urls_preview
                else ""
            )
        )
        _log_step(db, conversation_id, "ACT", act_text, collected_steps)

        # 3. OBSERVE
        obs = _observe_evidence(query, all_evidence, attempt=attempt)
        observations.append(obs["summary"])
        obs_text = (
            f"Iteration {attempt + 1} | Sufficient: {obs['sufficient']}\n"
            f"Summary: {obs['summary']}"
            + (f"\nGaps: {obs['gaps']}" if obs.get("gaps") else "")
        )
        _log_step(db, conversation_id, "OBSERVE", obs_text, collected_steps)

        if obs["sufficient"] or attempt == MAX_RETRIES:
            break
        prior_feedback = obs.get("gaps") or "Find deeper, authoritative primary sources."

    # 4. SYNTHESIZE
    report = _synthesize_report(query, all_evidence, observations)
    _log_step(
        db,
        conversation_id,
        "SYNTHESIZE",
        f"Synthesized structured research report ({len(report)} chars) from {len(all_evidence)} evidence passages.",
        collected_steps,
    )

    return {
        "response": report,
        "steps": collected_steps,
    }
