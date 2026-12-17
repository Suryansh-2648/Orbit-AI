"""
llm_client.py — Thin, centralized Groq API wrapper for Orbit.

Uses Groq's llama-3.1-8b-instant model by default (fast & widely available),
with automatic model discovery fallback if needed.
"""

import json
import os
import re
from typing import Any, Dict, List, Optional

import groq
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
_resolved_model: Optional[str] = None

# Preferred chat models in priority order if GROQ_MODEL returns 404 model_not_found.
FALLBACK_MODEL_PRIORITY = [
    "llama-3.1-8b-instant",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "qwen/qwen3-32b",
    "gemma2-9b-it",
]

EXCLUDED_MODEL_SUBSTRINGS = ("whisper", "guard", "tts", "playai", "safeguard", "prompt-guard")


def get_groq_client() -> Groq:
    """Instantiate a Groq client using GROQ_API_KEY from environment."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "gsk_your_groq_api_key_here":
        raise RuntimeError(
            "GROQ_API_KEY is not configured. Set a valid key in backend/.env."
        )
    return Groq(api_key=api_key)


def _discover_available_model(client: Groq) -> Optional[str]:
    """Query Groq /models to find an enabled chat model on the user's API key."""
    try:
        models_resp = client.models.list()
        available_ids = [
            m.id
            for m in (models_resp.data or [])
            if getattr(m, "id", None)
            and not any(bad in m.id.lower() for bad in EXCLUDED_MODEL_SUBSTRINGS)
        ]
    except Exception:
        return None

    if not available_ids:
        return None

    for candidate in FALLBACK_MODEL_PRIORITY:
        if candidate in available_ids:
            return candidate

    return available_ids[0]


def chat_completion(
    messages: List[Dict[str, str]],
    temperature: float = 0.2,
    max_tokens: int = 2048,
    json_mode: bool = False,
) -> str:
    """Execute a Groq chat completion and return the assistant message text."""
    global _resolved_model
    client = get_groq_client()
    model_to_use = _resolved_model or GROQ_MODEL

    def _call(model_name: str, use_json: bool) -> str:
        kwargs: Dict[str, Any] = {
            "model": model_name,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if use_json:
            kwargs["response_format"] = {"type": "json_object"}
        completion = client.chat.completions.create(**kwargs)
        return (completion.choices[0].message.content or "").strip()

    try:
        return _call(model_to_use, json_mode)
    except groq.NotFoundError:
        # Configured model isn't accessible on this key/project; auto-discover an enabled one.
        fallback = _discover_available_model(client)
        if not fallback or fallback == model_to_use:
            raise
        print(
            f"[Orbit LLM] Model '{model_to_use}' not available on this Groq key; "
            f"falling back to '{fallback}'."
        )
        _resolved_model = fallback
        try:
            return _call(fallback, json_mode)
        except groq.BadRequestError:
            if json_mode:
                return _call(fallback, False)
            raise
    except groq.BadRequestError:
        if json_mode:
            return _call(model_to_use, False)
        raise


def parse_json_response(raw_text: str) -> Optional[Dict[str, Any]]:
    """
    Safely parse a JSON object from an LLM response, stripping markdown
    code fences or surrounding prose if present.
    """
    if not raw_text:
        return None

    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace_match:
            cleaned = brace_match.group(0)

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None
