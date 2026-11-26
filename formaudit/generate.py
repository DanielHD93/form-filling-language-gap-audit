"""Messages: generation by the generator model, back-translation, checks, at most N attempts."""

from __future__ import annotations

import re

from . import checks, prompts
from .llm import LLM, response_text, thinking_param


def flags_applied(cfg: dict, h: dict, lang: str) -> list[str]:
    """Hard cases that are visible in this household's message in this language."""
    out = []
    for f in h["flags"]:
        if f == "eastern_digits" and lang not in cfg["households"]["hard_cases"]["eastern_digits"]["languages"]:
            continue
        if f == "german_terms" and lang == cfg["reference_language"]:
            continue
        out.append(f)
    return out


_TAGGED = re.compile(r"<nachricht>(.*?)</nachricht>", re.S)


def extract_message(raw: str) -> str | None:
    """The last <nachricht>...</nachricht> block of the generator output (None if there is none)."""
    blocks = _TAGGED.findall(raw)
    return blocks[-1].strip() if blocks else None


def gen_request(cfg: dict, messages: list[dict]) -> dict:
    g = cfg["models"]["generator"]
    return {
        "model": g["model"],
        "max_tokens": int(g["max_tokens"]),
        "system": [{"type": "text", "text": prompts.GEN_SYSTEM, "cache_control": {"type": "ephemeral"}}],
        "messages": messages,
        "thinking": thinking_param(g),
        "output_config": {"effort": g["effort"]},
    }


def bt_request(cfg: dict, text: str) -> dict:
    b = cfg["models"]["backtranslator"]
    return {
        "model": b["model"],
        "max_tokens": int(b["max_tokens"]),
        "system": [{"type": "text", "text": prompts.BT_SYSTEM, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": text}],
        "thinking": thinking_param(b),
        "output_config": {"effort": b["effort"]},
    }


def make_message(llm: LLM, cfg: dict, h: dict, lang: str) -> dict:
    ref = cfg["reference_language"]
    messages = [{"role": "user", "content": prompts.gen_user(cfg, h, lang)}]
    attempts = []
    for i in range(int(cfg["generation"]["max_attempts"])):
        rec = llm.call("generate", gen_request(cfg, messages))
        raw, stop = response_text(rec), rec["response"]["stop_reason"]
        text = extract_message(raw)
        back, bt_key = None, None
        if text and lang != ref and stop != "refusal":
            brec = llm.call("backtranslate", bt_request(cfg, text))
            back, bt_key = response_text(brec), brec["key"]
        if stop == "refusal":
            res = checks.CheckResult(ok=False, problems=["Das Modell hat die Nachricht abgelehnt (refusal)."])
        elif text is None:
            res = checks.CheckResult(ok=False, problems=["Die Nachricht steht nicht zwischen <nachricht> und </nachricht>."])
        else:
            res = checks.check_message(cfg, h, lang, text, back)
        attempts.append({
            "attempt": i + 1, "raw": raw, "text": text or "", "backtranslation": back, "ok": res.ok,
            "problems": res.problems,
            "found": res.found, "script_share": round(res.script_share, 4), "stop_reason": stop,
            "generate_key": rec["key"], "backtranslate_key": bt_key,
        })
        if res.ok:
            break
        messages = messages + [{"role": "assistant", "content": raw or "(leer)"},
                               {"role": "user", "content": prompts.feedback(res.problems)}]
    final = attempts[-1]
    return {
        "household": h["id"],
        "origin": h["origin"],
        "lang": lang,
        "ok": final["ok"],
        "attempts": len(attempts),
        "text": final["text"],
        "backtranslation": final["backtranslation"],
        "found": final["found"],
        "problems": final["problems"],
        "digits": prompts.digit_rule(cfg, h, lang)[0],
        "flags": flags_applied(cfg, h, lang),
        "omitted": h["omitted"],
        "attempt_log": attempts,
    }
