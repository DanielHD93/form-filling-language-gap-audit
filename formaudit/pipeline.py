"""Run order: households -> messages (generate.build_messages) -> form filling, one round per replicate."""

from __future__ import annotations

from .extract import extract_request, parse_output
from .generate import build_messages  # noqa: F401  (re-exported for the command line)
from .llm import LLM
from . import score


def build_extractions(llm: LLM, cfg: dict, households: list[dict], messages: list[dict],
                      systems: list[tuple[dict, int]], log=print) -> list[dict]:
    """systems: (system config, number of runs). Only messages that passed the checks are filled in.
    Each replicate is one round (one Message Batch in batch mode), so the cost brake sees every round."""
    by_id = {h["id"]: h for h in households}
    ok = [m for m in messages if m["ok"]]
    out = []
    for system, runs in systems:
        for rep in range(runs):
            calls = [("extract", extract_request(cfg, system, m["text"]), rep) for m in ok]
            recs = llm.run_many(calls, f"form fillings {system['name']} run {rep + 1}")
            for m, rec in zip(ok, recs):
                h = by_id[m["household"]]
                status, output = ("call_failed", None) if rec is None else parse_output(rec)
                out.append({
                    "system": system["name"], "model": system["model"], "household": h["id"], "origin": h["origin"],
                    "lang": m["lang"], "run": rep + 1, "status": status, "output": output,
                    "scores": score.score_form(h["expected"], output), "key": rec["key"] if rec else None,
                })
    order = {(h["id"], lang): i for i, (h, lang) in enumerate((h, l) for h in households for l in cfg["languages"])}
    names = [s["name"] for s, _ in systems]
    out.sort(key=lambda x: (names.index(x["system"]), order[(x["household"], x["lang"])], x["run"]))
    return out
