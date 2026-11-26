"""Cost of a (pilot) run from the calls it used, and the extrapolation to the full run."""

from __future__ import annotations

import json
from pathlib import Path

from .config import active_systems, comparison_languages
from .llm import LLM


def used_calls(llm: LLM, messages: list[dict], extractions: list[dict]) -> list[dict]:
    """The cache records behind the given messages and form fillings (each call once)."""
    keys: dict[str, str] = {}
    for m in messages:
        for a in m["attempt_log"]:
            if a["generate_key"]:
                keys[a["generate_key"]] = "generate_household" if a["source"] == "household" else "generate"
            if a["backtranslate_key"]:
                keys[a["backtranslate_key"]] = "backtranslate"
    for x in extractions:
        if x["key"]:
            keys[x["key"]] = "extract"
    return [json.loads(llm.path(kind, key).read_text(encoding="utf-8")) for key, kind in keys.items()]


def _stats(recs: list[dict]) -> dict:
    n = len(recs)
    usd = sum(r["cost_usd"] for r in recs)
    out_tok = sum(r["response"]["usage"].get("output_tokens", 0) for r in recs)
    return {"n": n, "usd": usd, "usd_per_call": usd / n if n else None, "out_tokens_mean": out_tok / n if n else None}


def run_profile(cfg: dict, recs: list[dict]) -> dict[str, dict]:
    by: dict[str, list[dict]] = {}
    for r in recs:
        kind = r["material"]["kind"]
        if kind == "extract":
            kind = f"extract:{r['material']['request']['model']}"
        by.setdefault(kind, []).append(r)
    return {k: _stats(v) for k, v in sorted(by.items())}


def full_run_estimate(cfg: dict, profile: dict[str, dict], messages: list[dict], min_rewrite: float = 0.10,
                      min_back: float = 0.15) -> dict:
    """Full run = all households. Rates of rewrites and back-translations come from the pilot, with a
    floor (min_rewrite, min_back) because two households say little about rare failures."""
    n_hh = int(cfg["households"]["per_origin"]) * len(cfg["households"]["origins"])
    n_msgs = n_hh * len(cfg["languages"])
    n_nonref = n_hh * len(comparison_languages(cfg))
    pilot_msgs = len(messages)
    pilot_nonref = sum(m["lang"] != cfg["reference_language"] for m in messages)
    rewrite_rate = profile.get("generate", {}).get("n", 0) / max(1, pilot_msgs)
    back_rate = profile.get("backtranslate", {}).get("n", 0) / max(1, pilot_nonref)
    # A rewrite costs about a ninth of a household call plus the feedback; without a measured rewrite
    # its cost is taken as a quarter of a household call (conservative).
    hh = profile["generate_household"]["usd_per_call"]
    rewrite_cost = profile.get("generate", {}).get("usd_per_call") or hh / 4
    back_cost = profile.get("backtranslate", {}).get("usd_per_call") or hh / 6
    rows = [("messages, one call per household", n_hh, hh),
            ("rewritten messages", n_msgs * max(rewrite_rate, min_rewrite), rewrite_cost),
            ("back-translations where needed", n_nonref * max(back_rate, min_back), back_cost)]
    for s in active_systems(cfg):
        per = profile.get(f"extract:{s['model']}", {}).get("usd_per_call")
        rows.append((f"form fillings {s['name']} ({s['runs']} runs)", n_msgs * int(s["runs"]), per or 0.0))
    out = [{"item": item, "calls": calls, "usd_per_call": per, "usd": calls * per} for item, calls, per in rows]
    return {"rows": out, "total_usd": sum(r["usd"] for r in out), "rewrite_rate": rewrite_rate,
            "back_rate": back_rate, "min_rewrite": min_rewrite, "min_back": min_back}
