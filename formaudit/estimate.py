"""Cost estimate for a full run from the token use of calls already in the cache (e.g. the pilot)."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from .config import active_systems, comparison_languages
from .llm import iter_cache


def cache_profile(cfg: dict) -> dict[tuple[str, str], dict]:
    """Per (kind, model): number of calls, mean tokens and mean cost."""
    acc: dict[tuple[str, str], dict] = defaultdict(lambda: {"n": 0, "in": 0, "out": 0, "cr": 0, "cw": 0, "usd": 0.0})
    for _, rec in iter_cache(Path(cfg["api"]["cache_dir"])):
        m = rec["material"]
        a = acc[(m["kind"], m["request"]["model"])]
        u = rec["response"]["usage"]
        a["n"] += 1
        a["in"] += u.get("input_tokens") or 0
        a["out"] += u.get("output_tokens") or 0
        a["cr"] += u.get("cache_read_input_tokens") or 0
        a["cw"] += u.get("cache_creation_input_tokens") or 0
        a["usd"] += rec.get("cost_usd", 0.0)
    return dict(acc)


def full_run_estimate(cfg: dict, pilot_messages: list[dict], include_optional: bool = True,
                      margin: float = 0.2) -> dict:
    prof = cache_profile(cfg)
    n_hh = int(cfg["households"]["per_origin"]) * len(cfg["households"]["origins"])
    n_langs = len(cfg["languages"])
    n_msgs = n_hh * n_langs
    n_nonref = n_hh * len(comparison_languages(cfg))
    ref = cfg["reference_language"]
    att_all = sum(m["attempts"] for m in pilot_messages) / max(1, len(pilot_messages))
    nonref = [m for m in pilot_messages if m["lang"] != ref]
    att_nonref = sum(m["attempts"] for m in nonref) / max(1, len(nonref))
    ok_rate = sum(m["ok"] for m in pilot_messages) / max(1, len(pilot_messages))

    def mean(kind: str, model: str) -> float:
        a = prof.get((kind, model))
        return a["usd"] / a["n"] if a and a["n"] else float("nan")

    g, b = cfg["models"]["generator"]["model"], cfg["models"]["backtranslator"]["model"]
    rows = [("generate", g, n_msgs * att_all, mean("generate", g)),
            ("backtranslate", b, n_nonref * att_nonref, mean("backtranslate", b))]
    systems = [s for s in cfg["models"]["systems"] if include_optional or s in active_systems(cfg)]
    for s in systems:
        rows.append((f"extract:{s['name']}", s["model"], n_msgs * ok_rate * int(s["runs"]), mean("extract", s["model"])))
    spent = sum(a["usd"] for a in prof.values())
    out_rows, total = [], 0.0
    for kind, model, calls, per_call in rows:
        cost = calls * per_call
        total += cost
        out_rows.append({"kind": kind, "model": model, "calls": calls, "usd_per_call": per_call, "usd": cost})
    return {"rows": out_rows, "full_run_usd": total, "with_margin_usd": total * (1 + margin), "margin": margin,
            "spent_so_far_usd": spent, "attempts_per_message": att_all, "ok_rate": ok_rate, "profile": prof}
