"""Recompute everything from cache/ without the API, compare with results/, check counts and hashes."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

from . import readme, report
from .config import active_systems
from .estimate import used_calls
from .files import jsonl_text, sha256_file
from .finalize import README, cost_info, is_main_results, result_texts
from .households import make_households
from .llm import LLM, CacheMiss, canonical
from .pipeline import build_extractions, build_messages


class Checker:
    def __init__(self, log: Callable[[str], None]):
        self.log = log
        self.failures = 0

    def check(self, ok: bool, what: str, detail: str = "") -> bool:
        self.log(f"[{'ok' if ok else 'FAIL'}] {what}" + (f" — {detail}" if detail else ""))
        self.failures += not ok
        return ok


def _quiet(_: str) -> None:
    pass


def verify(cfg: dict, results_dir: Path, log: Callable[[str], None] = print) -> bool:
    c = Checker(log)
    sheet = results_dir / "acceptance_sheet.md"
    for name in (*report.RESULT_FILES, "acceptance_sheet.md"):
        if not (results_dir / name).exists():
            c.check(False, f"{results_dir / name} exists")
            return False
    text = {name: (results_dir / name).read_text(encoding="utf-8") for name in report.RESULT_FILES}

    recorded = report.parse_sheet_hashes(sheet)
    for name in report.RESULT_FILES:
        actual = sha256_file(results_dir / name)
        c.check(actual == recorded.get(name), f"SHA-256 of {name}", actual)
    c.check(cfg["_sha256"] == recorded.get("config.yaml"), "config.yaml unchanged since the run", cfg["_sha256"])

    households = make_households(cfg)
    c.check(jsonl_text(households) == text["households.jsonl"], "households.jsonl regenerated from the seed")

    llm = LLM(cfg, offline=True, log=_quiet)
    systems = [(s, int(s["runs"])) for s in active_systems(cfg)]
    try:
        messages = build_messages(llm, cfg, households, _quiet)
        extractions = build_extractions(llm, cfg, households, messages, systems, _quiet)
    except CacheMiss as exc:
        c.check(False, "every API call is in cache/", str(exc))
        return False
    c.check(jsonl_text(messages) == text["messages.jsonl"], "messages.jsonl recomputed from cache/ (generation, checks)")
    c.check(jsonl_text(extractions) == text["extractions.jsonl"], "extractions.jsonl recomputed from cache/ (scoring)")

    recs = used_calls(llm, messages, extractions)
    bad = [r["key"][:12] for r in recs
           if hashlib.sha256(canonical(r["material"]).encode("utf-8")).hexdigest() != r["key"]]
    c.check(not bad, f"{len(recs)} cache records match their SHA-256 keys", ", ".join(bad[:5]))
    costs = cost_info(cfg, llm, messages, extractions)
    c.check(costs["manifest"] == recorded.get("cache (used calls)"), "cache manifest SHA-256", costs["manifest"])

    n_hh = int(cfg["households"]["per_origin"]) * len(cfg["households"]["origins"])
    n_msgs = n_hh * len(cfg["languages"])
    ok = [m for m in messages if m["ok"]]
    runs = sum(r for _, r in systems)
    c.check(len(households) == n_hh, "number of households", f"{len(households)} of {n_hh}")
    c.check(len(messages) == n_msgs and len({(m['household'], m['lang']) for m in messages}) == n_msgs,
            "one message per household and language", f"{len(messages)} of {n_msgs}")
    c.check(len(extractions) == len(ok) * runs, "form fillings = passed messages × runs",
            f"{len(extractions)} = {len(ok)} × {runs}")
    c.check(all(len(x["scores"]) == 12 for x in extractions), "12 scored fields per form")

    rows, patterns, summary_txt, patterns_txt = result_texts(cfg, households, messages, extractions)
    c.check(summary_txt == text["summary.csv"], "summary.csv recomputed (bootstrap, verdicts, p-values)")
    c.check(patterns_txt == text["error_patterns.csv"], "error_patterns.csv recomputed")
    if is_main_results(results_dir) and README.exists():
        bad_blocks = readme.check(README, readme.blocks(rows, patterns, costs, cfg, len(households)))
        c.check(not bad_blocks, "README.md tables, cost and run time match the results", ", ".join(bad_blocks))
    log(f"verify: {'all checks passed' if c.failures == 0 else f'{c.failures} check(s) failed'}")
    return c.failures == 0
