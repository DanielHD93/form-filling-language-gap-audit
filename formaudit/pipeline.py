"""Run order: households -> messages (generate, back-translate, check) -> form filling (N runs per system)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from .extract import run_extraction
from .generate import make_message
from .llm import LLM


def _parallel(fn, jobs: list, workers: int, log, label: str) -> list:
    results = [None] * len(jobs)
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fn, *job): i for i, job in enumerate(jobs)}
        for fut in as_completed(futures):
            results[futures[fut]] = fut.result()
            done += 1
            if done % 25 == 0 or done == len(jobs):
                log(f"  {label}: {done}/{len(jobs)}")
    return results


def build_messages(llm: LLM, cfg: dict, households: list[dict], log=print) -> list[dict]:
    langs = list(cfg["languages"])
    jobs = [(llm, cfg, h, lang) for h in households for lang in langs]
    return _parallel(make_message, jobs, int(cfg["api"]["concurrency"]), log, "messages")


def build_extractions(llm: LLM, cfg: dict, households: list[dict], messages: list[dict], systems: list[tuple[dict, int]],
                      log=print) -> list[dict]:
    """systems: (system config, number of runs). Only messages that passed the checks are filled in."""
    by_id = {h["id"]: h for h in households}
    jobs = [(llm, cfg, system, by_id[m["household"]], m, rep)
            for system, runs in systems for m in messages if m["ok"] for rep in range(runs)]
    return _parallel(run_extraction, jobs, int(cfg["api"]["concurrency"]), log, "form fillings")
