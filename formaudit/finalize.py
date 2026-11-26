"""After the API part: evaluation, result files, chart, acceptance sheet, README blocks."""

from __future__ import annotations

import json
from pathlib import Path

from . import chart, readme, report
from .estimate import used_calls
from .evaluate import PATTERN_COLUMNS, SUMMARY_COLUMNS, evaluate
from .llm import LLM, iter_cache

README = Path("README.md")


def is_main_results(results_dir: Path) -> bool:
    return results_dir.resolve() == Path("results").resolve()


def cost_info(cfg: dict, llm: LLM, messages: list[dict], extractions: list[dict]) -> dict:
    recs = used_calls(llm, messages, extractions)
    by_kind: dict[str, list] = {}
    for r in recs:
        kind = r["material"]["kind"]
        if kind == "extract":
            kind = f"extract ({r['material']['request']['model']})"
        a = by_kind.setdefault(kind, [0, 0.0])
        a[0] += 1
        a[1] += r["cost_usd"]
    cache = [rec for _, rec in iter_cache(llm.cache_dir)]
    batch_ids = {r["batch_id"] for r in recs if r.get("batch_id")}
    seconds: dict[str, int] = {}
    log_path = llm.cache_dir / "batches.jsonl"
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            b = json.loads(line)
            if b["batch_id"] in batch_ids:
                seconds[b["batch_id"]] = max(seconds.get(b["batch_id"], 0), int(b["seconds"]))
    return {
        "by_kind": {k: (v[0], v[1]) for k, v in by_kind.items()},
        "used_calls": len(recs), "used_usd": sum(r["cost_usd"] for r in recs),
        "cache_calls": len(cache), "cache_usd": sum(r.get("cost_usd", 0.0) for r in cache),
        "manifest": report.cache_manifest_sha256(recs),
        "batches": len(batch_ids), "batch_minutes": sum(seconds.values()) / 60.0,
    }


def result_texts(cfg: dict, households: list[dict], messages: list[dict], extractions: list[dict]
                 ) -> tuple[list[dict], list[dict], str, str]:
    rows, patterns = evaluate(cfg, households, messages, extractions)
    return rows, patterns, report.csv_text(rows, SUMMARY_COLUMNS), report.csv_text(patterns, PATTERN_COLUMNS)


def finalize(cfg: dict, out: Path, households: list[dict], messages: list[dict], extractions: list[dict],
             llm: LLM, log=print) -> int:
    rows, patterns, summary_txt, patterns_txt = result_texts(cfg, households, messages, extractions)
    (out / "summary.csv").write_text(summary_txt, encoding="utf-8", newline="\n")
    (out / "error_patterns.csv").write_text(patterns_txt, encoding="utf-8", newline="\n")
    costs = cost_info(cfg, llm, messages, extractions)
    chart.write_chart(rows, cfg, out)
    report.write_acceptance_sheet(out / "acceptance_sheet.md", cfg, households, messages, extractions, rows, costs, out)
    if is_main_results(out) and README.exists():
        missing = readme.update(README, readme.blocks(rows, patterns, costs, cfg, len(households)))
        log("README.md: generated blocks updated" + (f"; markers not found: {', '.join(missing)}" if missing else ""))
    log("")
    log(report.console_table(rows))
    log(f"results written to {out}/")
    return 0
