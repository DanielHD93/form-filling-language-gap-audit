"""Command line: python -m formaudit {households,run,estimate,verify}."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import pilot
from .config import active_systems, load_config
from .estimate import full_run_estimate, run_profile, used_calls
from .files import read_jsonl, write_jsonl
from .households import households_jsonl, make_households
from .llm import LLM, BudgetExceeded
from .pipeline import build_extractions, build_messages


def log(msg: str) -> None:
    print(msg, flush=True)


def cmd_households(cfg: dict, args) -> int:
    for h in make_households(cfg):
        e = h["expected"]
        log(f"{h['id']:5s} {e['vorname'] or '-':11s} {e['familienname'] or '-':12s} omitted={h['omitted']:17s} "
            f"flags={','.join(h['flags']) or '-'}")
    return 0


def _pilot_systems(cfg: dict) -> list[tuple[dict, int]]:
    systems = [(s, int(s["runs"])) for s in active_systems(cfg)]
    extra = int(cfg["pilot"].get("optional_system_runs", 0))
    if extra:
        systems += [(s, extra) for s in cfg["models"]["systems"] if s.get("optional") and not s.get("enabled")]
    return systems


def _costs(cfg: dict, llm: LLM, messages: list[dict], extractions: list[dict]) -> list[str]:
    recs = used_calls(llm, messages, extractions)
    profile = run_profile(cfg, recs)
    est = full_run_estimate(cfg, profile, messages)
    return pilot.cost_lines(profile, est, sum(r["cost_usd"] for r in recs), llm.spent,
                            float(cfg["budget"]["max_usd"]))


def cmd_pilot(cfg: dict, args) -> int:
    out = Path(args.results_dir or "runs/minipilot")
    wanted = cfg["pilot"]["households"]
    households = [h for h in make_households(cfg) if h["id"] in wanted]
    llm = LLM(cfg, log=log)
    log(f"pilot: {len(households)} households x {len(cfg['languages'])} languages, api mode "
        f"{cfg['api'].get('mode', 'sync')}; spent so far {llm.spent:.4f} USD, brake at "
        f"{float(cfg['budget']['max_usd']):.2f} USD")
    try:
        messages = build_messages(llm, cfg, households, log)
        extractions = build_extractions(llm, cfg, households, messages, _pilot_systems(cfg), log)
    except BudgetExceeded as exc:
        log(f"stopped: {exc}")
        return 2
    out.mkdir(parents=True, exist_ok=True)
    (out / "households.jsonl").write_text(households_jsonl(households), encoding="utf-8", newline="\n")
    write_jsonl(out / "messages.jsonl", messages)
    write_jsonl(out / "extractions.jsonl", extractions)
    costs = _costs(cfg, llm, messages, extractions)
    pilot.write_report(out / "pilot_report.md", cfg, households, messages, extractions, costs)
    if llm.failures:
        log(f"failed calls: {llm.failures}")
    log(f"new calls: {llm.new_calls}, new cost {llm.new_cost:.4f} USD")
    log("\n".join(costs))
    log(f"report: {out / 'pilot_report.md'}")
    return 0


def cmd_estimate(cfg: dict, args) -> int:
    d = Path(args.pilot_dir)
    llm = LLM(cfg, offline=True, log=log)
    log("\n".join(_costs(cfg, llm, read_jsonl(d / "messages.jsonl"), read_jsonl(d / "extractions.jsonl"))))
    return 0


def cmd_run(cfg: dict, args) -> int:
    """Full run: all households, cached and resumable; then the evaluation (finalize)."""
    out = Path(args.results_dir or "results")
    households = make_households(cfg)
    llm = LLM(cfg, log=log)
    log(f"run: {len(households)} households x {len(cfg['languages'])} languages, api mode "
        f"{cfg['api'].get('mode', 'sync')}; spent so far {llm.spent:.4f} USD, brake at "
        f"{float(cfg['budget']['max_usd']):.2f} USD")
    t0 = time.time()
    try:
        messages = build_messages(llm, cfg, households, log)
        systems = [(s, int(s["runs"])) for s in active_systems(cfg)]
        extractions = build_extractions(llm, cfg, households, messages, systems, log)
    except BudgetExceeded as exc:
        log(f"stopped: {exc}")
        return 2
    write_jsonl(out / "households.jsonl", households)
    write_jsonl(out / "messages.jsonl", messages)
    write_jsonl(out / "extractions.jsonl", extractions)
    log(f"raw outputs written to {out}/ in {time.time() - t0:.0f} s; new calls {llm.new_calls}, "
        f"new cost {llm.new_cost:.4f} USD, total {llm.spent:.4f} USD")
    if llm.failures:
        log(f"failed calls: {llm.failures}")
    from .finalize import finalize
    return finalize(cfg, out, households, messages, extractions, llm, log)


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
    run.add_argument("--results-dir", help="output directory (default: results, or runs/minipilot with --pilot)")
    est = sub.add_parser("estimate", help="cost estimate for the full run from the cached pilot calls")
    est.add_argument("--pilot-dir", default="runs/minipilot")
    ver = sub.add_parser("verify", help="recompute everything from cache/ without the API; check counts and hashes")
    ver.add_argument("--results-dir", default="results")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    if args.command == "households":
        return cmd_households(cfg, args)
    if args.command == "estimate":
        return cmd_estimate(cfg, args)
    if args.command == "run" and args.pilot:
        return cmd_pilot(cfg, args)
    if args.command == "run":
        return cmd_run(cfg, args)
    from .verify import verify
    return 0 if verify(cfg, Path(args.results_dir), log) else 1


if __name__ == "__main__":
    sys.exit(main())
