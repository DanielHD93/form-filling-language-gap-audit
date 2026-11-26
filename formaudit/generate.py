"""Messages: one generator call per household for all nine languages, checks, a back-translation
only where the message itself does not settle a check, and single rewrites of failed messages.

Everything runs in rounds (all households at once), so each round can be one Message Batch:
round 1 writes all messages, every later round rewrites only the messages that failed.
"""

from __future__ import annotations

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


def _system() -> list[dict]:
    return [{"type": "text", "text": prompts.GEN_SYSTEM, "cache_control": {"type": "ephemeral"}}]


def household_request(cfg: dict, h: dict) -> dict:
    g = cfg["models"]["generator"]
    return {
        "model": g["model"],
        "max_tokens": int(g["max_tokens"]),
        "system": _system(),
        "messages": [{"role": "user", "content": prompts.gen_household_user(cfg, h)}],
        "thinking": thinking_param(g),
        "output_config": {"effort": g["effort"]},
    }


def single_request(cfg: dict, h: dict, lang: str, failed_text: str, problems: list[str]) -> dict:
    """Rewrite one message: the failed message and its problems are given as feedback."""
    g = cfg["models"]["generator"]
    previous = f'<nachricht sprache="{lang}">{failed_text}</nachricht>' if failed_text else "(keine Nachricht)"
    return {
        "model": g["model"],
        "max_tokens": int(g.get("max_tokens_single", g["max_tokens"])),
        "system": _system(),
        "messages": [{"role": "user", "content": prompts.gen_single_user(cfg, h, lang)},
                     {"role": "assistant", "content": previous},
                     {"role": "user", "content": prompts.feedback(lang, problems)}],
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


def _new_attempt(number: int, source: str, lang: str, rec: dict | None) -> dict:
    text, stop, problems = "", None, []
    if rec is None:
        problems = ["Der Aufruf ist fehlgeschlagen."]
    else:
        stop = rec["response"]["stop_reason"]
        if stop == "refusal":
            problems = ["Das Modell hat die Nachricht abgelehnt (refusal)."]
        else:
            text = prompts.parse_messages(response_text(rec)).get(lang, "")
            if not text:
                problems = [f'Keine Nachricht zwischen <nachricht sprache="{lang}"> und </nachricht>.']
    return {"attempt": number, "source": source, "text": text, "backtranslation": None, "problems": problems,
            "pending": [], "found": {}, "script_share": None, "stop_reason": stop,
            "generate_key": rec["key"] if rec else None, "backtranslate_key": None}


def _apply(a: dict, res: checks.CheckResult) -> None:
    a.update(problems=res.problems, pending=res.pending, found=res.found, script_share=round(res.script_share, 4))


def build_messages(llm: LLM, cfg: dict, households: list[dict], log=print) -> list[dict]:
    langs = list(cfg["languages"])
    by_id = {h["id"]: h for h in households}
    max_attempts = int(cfg["generation"]["max_attempts"])
    attempts: dict[tuple[str, str], list[dict]] = {}

    recs = llm.run_many([("generate_household", household_request(cfg, h), 0) for h in households],
                        "messages (one call per household)")
    for h, rec in zip(households, recs):
        for lang in langs:
            attempts[(h["id"], lang)] = [_new_attempt(1, "household", lang, rec)]
    settled: set[tuple[str, str]] = set()

    for round_no in range(1, max_attempts + 1):
        current = [k for k in attempts if k not in settled]
        need_back = []
        for hid, lang in current:
            a = attempts[(hid, lang)][-1]
            if a["problems"]:
                continue
            res = checks.check_message(cfg, by_id[hid], lang, a["text"], None)
            _apply(a, res)
            if not res.problems and res.pending:
                need_back.append((hid, lang))
        if need_back:
            brecs = llm.run_many([("backtranslate", bt_request(cfg, attempts[k][-1]["text"]), 0) for k in need_back],
                                 "back-translations")
            for k, brec in zip(need_back, brecs):
                a = attempts[k][-1]
                if brec is None:
                    a.update(problems=["Die Rückübersetzung ist fehlgeschlagen."], pending=[])
                    continue
                back = response_text(brec)
                res = checks.check_message(cfg, by_id[k[0]], k[1], a["text"], back)
                _apply(a, res)
                a.update(backtranslation=back, backtranslate_key=brec["key"])
        retry = []
        for k in current:
            a = attempts[k][-1]
            if not a["problems"] and not a["pending"]:
                settled.add(k)
            elif round_no == max_attempts:
                settled.add(k)
            else:
                retry.append(k)
        log(f"  round {round_no}: {len(current) - len(retry)} settled, {len(retry)} to rewrite, "
            f"{len(need_back)} back-translated")
        if not retry:
            break
        reqs = [("generate", single_request(cfg, by_id[hid], lang, attempts[(hid, lang)][-1]["text"],
                                            attempts[(hid, lang)][-1]["problems"]), 0) for hid, lang in retry]
        for k, rec in zip(retry, llm.run_many(reqs, "rewritten messages")):
            attempts[k].append(_new_attempt(round_no + 1, "single", k[1], rec))

    out = []
    for h in households:
        for lang in langs:
            log_ = attempts[(h["id"], lang)]
            final = log_[-1]
            ok = not final["problems"] and not final["pending"]
            out.append({
                "household": h["id"], "origin": h["origin"], "lang": lang, "ok": ok, "attempts": len(log_),
                "text": final["text"], "backtranslation": final["backtranslation"], "found": final["found"],
                "problems": final["problems"] + [f"ungeklärt: {p}" for p in final["pending"]],
                "digits": prompts.digit_rule(cfg, h, lang)[0], "flags": flags_applied(cfg, h, lang),
                "omitted": h["omitted"], "attempt_log": log_,
            })
    return out
