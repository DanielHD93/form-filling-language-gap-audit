"""The systems under test: fill the form (structured JSON output) from each message, N runs."""

from __future__ import annotations

import json

from . import prompts, score
from .config import FIELDS
from .llm import LLM, response_text, thinking_param


def extract_request(cfg: dict, system: dict, text: str) -> dict:
    return {
        "model": system["model"],
        "max_tokens": int(system["max_tokens"]),
        "system": [{"type": "text", "text": prompts.EXTRACT_SYSTEM, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": prompts.extract_user(text)}],
        "thinking": thinking_param(system),
        "output_config": {
            "effort": system["effort"],
            "format": {"type": "json_schema", "schema": prompts.extract_schema(cfg["nationality_options"])},
        },
    }


def parse_output(rec: dict) -> tuple[str, dict | None]:
    resp = rec["response"]
    if resp["stop_reason"] == "refusal":
        return "refusal", None
    if resp["stop_reason"] == "max_tokens":
        return "max_tokens", None
    try:
        data = json.loads(response_text(rec))
    except json.JSONDecodeError:
        return "invalid_json", None
    if not isinstance(data, dict) or set(data) != set(FIELDS):
        return "invalid_json", None
    return "ok", data


def run_extraction(llm: LLM, cfg: dict, system: dict, h: dict, msg: dict, replicate: int) -> dict:
    rec = llm.call("extract", extract_request(cfg, system, msg["text"]), replicate)
    status, output = parse_output(rec)
    return {
        "system": system["name"],
        "model": system["model"],
        "household": h["id"],
        "origin": h["origin"],
        "lang": msg["lang"],
        "run": replicate + 1,
        "status": status,
        "output": output,
        "scores": score.score_form(h["expected"], output),
        "key": rec["key"],
    }
