"""Command line: python -m formaudit {households,run,estimate,verify}."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import pilot
from .config import active_systems, load_config
from .estimate import full_run_estimate
from .households import households_jsonl, make_households
from .llm import LLM, BudgetExceeded
from .pipeline import build_extractions, build_messages


def log(msg: str) -> None:
    print(msg, flush=True)


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def cmd_households(cfg: dict, args) -> int:
    for h in make_households(cfg):
        e = h["expected"]
        log(f"{h['id']:5s} {e['vorname'] or '-':11s} {e['familienname'] or '-':12s} omitted={h['omitted']:17s} "
            f"flags={','.join(h['flags']) or '-'}")
    return 0


def cmd_pilot(cfg: dict, args) -> int:
    out = Path(args.results_dir or "runs/pilot")
    wanted = cfg["pilot"]["households"]
    households = [h for h in make_households(cfg) if h["id"] in wanted]
    llm = LLM(cfg, log=log)
    log(f"pilot: {len(households)} households × {len(cfg['languages'])} languages; spent so far "
        f"{llm.spent:.4f} USD of {float(cfg['budget']['max_usd']):.2f}")
    try:
        messages = build_messages(llm, cfg, households, log)
        systems = [(s, int(s["runs"])) for s in active_systems(cfg)]
        systems += [(s, int(cfg["pilot"]["optional_system_runs"])) for s in cfg["models"]["systems"]
                    if s.get("optional") and not s.get("enabled")]
        extractions = build_extractions(llm, cfg, households, messages, systems, log)
    except BudgetExceeded as exc:
        log(f"stopped: {exc}")
        return 2
    (out / "households.jsonl").parent.mkdir(parents=True, exist_ok=True)
    (out / "households.jsonl").write_text(households_jsonl(households), encoding="utf-8", newline="\n")
    write_jsonl(out / "messages.jsonl", messages)
    write_jsonl(out / "extractions.jsonl", extractions)
    est = full_run_estimate(cfg, messages)
    pilot.write_report(out / "pilot_report.md", cfg, households, messages, extractions, est)
    log(f"new calls: {llm.new_calls}, new cost {llm.new_cost:.4f} USD; total spent {llm.spent:.4f} USD")
    log("\n".join(pilot.estimate_lines(cfg, est)))
    log(f"report: {out / 'pilot_report.md'}")
    return 0


def cmd_estimate(cfg: dict, args) -> int:
    messages = read_jsonl(Path(args.pilot_dir) / "messages.jsonl")
    log("\n".join(pilot.estimate_lines(cfg, full_run_estimate(cfg, messages))))
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="python -m formaudit",
                                     description="Form-filling language-gap audit (German form, nine languages).")
    parser.add_argument("--config", default="config.yaml", help="configuration file (default: config.yaml)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("households", help="list the synthetic households (no API calls)")
    run = sub.add_parser("run", help="generate, check and fill in (cached, with cost brake), then evaluate")
    run.add_argument("--pilot", action="store_true", help="only the pilot households from config.yaml")
    run.add_argument("--results-dir", help="output directory (default: results, or runs/pilot with --pilot)")
    est = sub.add_parser("estimate", help="cost estimate for the full run from the cached pilot calls")
    est.add_argument("--pilot-dir", default="runs/pilot")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    if args.command == "households":
        return cmd_households(cfg, args)
    if args.command == "estimate":
        return cmd_estimate(cfg, args)
    if args.command == "run" and args.pilot:
        return cmd_pilot(cfg, args)
    raise SystemExit("full run: not available before the pilot has been approved")


if __name__ == "__main__":
    sys.exit(main())
