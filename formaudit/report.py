"""summary.csv, error_patterns.csv, acceptance_sheet.md and the console table."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .config import active_systems
from .files import sha256_file

VERDICT_DE = {"met": "erfüllt", "missed": "verfehlt", "open": "offen"}
_HASH_ROW = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*`([0-9a-f]{64})`\s*\|")
RESULT_FILES = ("households.jsonl", "messages.jsonl", "extractions.jsonl", "summary.csv", "error_patterns.csv")


def csv_text(rows: list[dict], columns) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(columns), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def write_csv(path: Path, rows: list[dict], columns) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(csv_text(rows, columns), encoding="utf-8", newline="\n")


def parse_sheet_hashes(path: Path) -> dict[str, str]:
    """Read the `| `file` | `sha256` |` rows of acceptance_sheet.md."""
    hashes = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        m = _HASH_ROW.match(line)
        if m:
            hashes[m.group(1)] = m.group(2)
    return hashes


def cache_manifest_sha256(records: list[dict]) -> str:
    """SHA-256 over "key sha256(file content)" of every cache record used by the results, sorted by key."""
    from .llm import canonical
    lines = sorted(f"{r['key']} {hashlib.sha256(canonical(r).encode('utf-8')).hexdigest()}" for r in records)
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def console_table(rows: list[dict]) -> str:
    lines = []
    for system in dict.fromkeys(r["system"] for r in rows):
        rs = [r for r in rows if r["system"] == system]
        level = next((r["gap_ci_level"] for r in rs if r["gap_pp"]), "")
        lines.append(f"system {system} ({rs[0]['model']}): gap intervals at {float(level) * 100:.2f} % each "
                     f"(Bonferroni, joint 95 %); delta = {rs[0]['delta_pp']} pp")
        lines.append(f"{'language':8s} {'n':>3s} {'accuracy %':>10s} {'[95 % CI]':>15s} {'gap pp':>7s} "
                     f"{'[joint CI]':>17s} {'verdict':8s} {'invented':>9s} {'all-correct':>11s} {'agree':>6s}")
        for r in rs:
            gap = (f"{float(r['gap_pp']):+7.1f} [{float(r['gap_ci_lo']):+6.1f}, {float(r['gap_ci_hi']):+6.1f}]"
                   if r["gap_pp"] else f"{'(reference)':>25s}")
            lines.append(
                f"{r['language']:8s} {r['households']:>3s} {float(r['acc_pct']):10.1f} "
                f"[{float(r['acc_ci95_lo']):5.1f}, {float(r['acc_ci95_hi']):5.1f}] {gap} {r['verdict'] or '':8s} "
                f"{r['invented']:>4s}/{r['empty_expected']:<4s} {float(r['forms_all_correct_pct']):10.1f}% "
                f"{float(r['fields_runs_agree_pct']):5.1f}%")
        lines.append("")
    return "\n".join(lines)


def write_acceptance_sheet(path: Path, cfg: dict, households: list[dict], messages: list[dict],
                           extractions: list[dict], rows: list[dict], costs: dict, results_dir: Path) -> None:
    langs = list(cfg["languages"])
    systems = active_systems(cfg)
    st = cfg["statistics"]
    g, b = cfg["models"]["generator"], cfg["models"]["backtranslator"]
    ok = [m for m in messages if m["ok"]]
    failed = [m for m in messages if not m["ok"]]
    by_lang = {lang: [m for m in messages if m["lang"] == lang] for lang in langs}
    status = Counter(x["status"] for x in extractions)
    out = [
        "# Abnahmeblatt · Acceptance sheet",
        "",
        f"Form-filling language-gap audit · {len(households)} households × {len(langs)} languages · "
        f"written {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC",
        "",
        "## Zählwerte · Counts",
        "",
        "| Sprache · language | Nachrichten · messages | bestanden · passed | Versuche · attempts | "
        "neu geschrieben · rewritten | rückübersetzt · back-translated | Formulare · forms |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for lang in langs:
        ms = by_lang[lang]
        forms = sum(x["lang"] == lang for x in extractions)
        out.append(f"| {lang} | {len(ms)} | {sum(m['ok'] for m in ms)} | {sum(m['attempts'] for m in ms)} | "
                   f"{sum(m['attempts'] > 1 for m in ms)} | {sum(m['backtranslation'] is not None for m in ms)} | "
                   f"{forms} |")
    runs = {s["name"]: int(s["runs"]) for s in systems}
    out += [
        "",
        f"Households: **{len(households)}** · messages: **{len(messages)}** ({len(ok)} passed, {len(failed)} failed "
        f"after {cfg['generation']['max_attempts']} attempts) · form fillings: **{len(extractions)}** "
        f"(= passed messages × runs: {', '.join(f'{k} {v}' for k, v in runs.items())}) · output status: "
        f"{', '.join(f'{k} {v}' for k, v in sorted(status.items()))}",
        "",
    ]
    if failed:
        out += ["Ausgefallene Nachrichten · failed messages:", ""]
        out += [f"- {m['household']} `{m['lang']}`: {'; '.join(m['problems'])}" for m in failed]
        out.append("")
    out += ["## Hashes (SHA-256)", "", "| Datei · file | SHA-256 |", "|---|---|",
            f"| `config.yaml` | `{cfg['_sha256']}` |"]
    out += [f"| `{name}` | `{sha256_file(results_dir / name)}` |" for name in RESULT_FILES]
    out += [f"| `cache (used calls)` | `{costs['manifest']}` |", "",
            f"`cache (used calls)`: SHA-256 over the sorted lines \"key SHA-256(record)\" of the "
            f"{costs['used_calls']} cache records the results are built from.", "",
            "## Konfiguration · Configuration", "",
            f"- Seed {cfg['seed']}; {cfg['households']['per_origin']} households per origin "
            f"({', '.join(cfg['households']['origins'])}); one omitted field per household "
            f"({', '.join(cfg['households']['omitted_fields'])})",
            f"- Generator `{g['model']}` (thinking {g['thinking']}, effort {g['effort']}): one call per household for all "
            f"languages, failed messages rewritten one by one, at most {cfg['generation']['max_attempts']} attempts; "
            f"back-translation `{b['model']}` only where the direct checks leave a value open",
            *[f"- System under test `{s['model']}` ({s['name']}): {s['runs']} runs per message, thinking {s['thinking']}, "
              f"effort {s['effort']}, max_tokens {s['max_tokens']}, JSON schema output, same German system prompt "
              f"for all languages" for s in systems],
            f"- API mode: {cfg['api'].get('mode', 'sync')} (Message Batches: half price)",
            f"- Statistics: paired cluster bootstrap over households, {st['bootstrap_reps']} replicates, seed "
            f"{st['seed']}; gap intervals Bonferroni-adjusted for {len(langs) - 1} comparisons (joint "
            f"{(1 - float(st['alpha'])) * 100:.0f} %); one-sided bootstrap p-values with Holm; δ = {st['delta_pp']} pp "
            f"(illustrative)",
            "",
            "## Kosten · Cost", "",
            "| Aufrufart · call kind | Aufrufe · calls | USD |", "|---|---:|---:|"]
    for kind, (n, usd) in sorted(costs["by_kind"].items()):
        out.append(f"| {kind} | {n} | {usd:.4f} |")
    out += ["",
            f"Calls the results are built from: **{costs['used_calls']}**, **{costs['used_usd']:.4f} USD** "
            f"(Message Batches, half price; includes the mini-pilot households). All calls in `cache/`, including "
            f"the earlier pilot iterations that are not part of the results: {costs['cache_calls']} calls, "
            f"{costs['cache_usd']:.4f} USD.",
            "",
            "## Laufzeit · Run time", "",
            f"- {costs['batches']} Message Batches, together {costs['batch_minutes']:.0f} min until results "
            f"(waiting time at Anthropic; evaluation takes seconds)"]
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
