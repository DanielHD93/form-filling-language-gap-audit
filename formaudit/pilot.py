"""Pilot report (step 1): messages with back-translation, filled forms and scores, plus the cost estimate."""

from __future__ import annotations

import json
from pathlib import Path

from .config import FIELDS, FIELD_TYPES
from .score import CORRECT

MARK = {"correct": "✓", "correct_empty": "✓ (leer)", "wrong": "✗", "missing": "✗ fehlt", "invented": "✗ erfunden",
        "failed": "✗ Ausfall"}
FLAG_DE = {"solar_calendar": "Sonnenkalender", "eastern_digits": "ostarabische/persische Ziffern",
           "self_correction": "Selbstkorrektur", "passport_spelling": "abweichende Passschreibweise",
           "german_terms": "deutsche Amtsbegriffe"}


def _v(x) -> str:
    return "null" if x is None else str(x)


def describe_household(h: dict) -> list[str]:
    d = h["details"]
    lines = [f"## {h['id']}", "", "| Feld | Typ | Sollwert |", "|---|---|---|"]
    for f in FIELDS:
        val = h["expected"][f]
        shown = _v(val) if val is not None else f"null (fehlt in allen Nachrichten; wahrer Wert {h['omitted_value']})"
        lines.append(f"| {f} | {FIELD_TYPES[f]} | {shown} |")
    marks = []
    for f in h["flags"]:
        txt = FLAG_DE[f]
        if f == "solar_calendar":
            sb = d["solar_birth"]
            txt += f" ({sb['day']}.{sb['month']}.{sb['year']} SH)"
        if f == "self_correction":
            sc = d["self_correction"]
            txt += f" ({sc['field']}: erst {sc['wrong']}, dann {sc['true']})"
        if f == "passport_spelling":
            part = d["passport_deviation"]
            txt += f" ({part}: üblich „{d['name_usual'][part]}“, Pass „{h['expected'][part]}“)"
        if f == "german_terms":
            txt += f" ({', '.join(d['german_terms'])})"
        marks.append(txt)
    lines += ["", f"Schwierige Fälle: {'; '.join(marks) or 'keine'}", ""]
    return lines


def write_report(path: Path, cfg: dict, households: list[dict], messages: list[dict], extractions: list[dict],
                 estimate: dict) -> None:
    out = ["# Pilot: 2 Haushalte × 9 Sprachen", ""]
    by_msg = {}
    for x in extractions:
        by_msg.setdefault((x["household"], x["lang"], x["system"]), []).append(x)
    for h in households:
        out += describe_household(h)
        for m in [m for m in messages if m["household"] == h["id"]]:
            name = cfg["languages"][m["lang"]]["name_de"]
            status = "bestanden" if m["ok"] else "NICHT bestanden: " + "; ".join(m["problems"])
            out += [f"### {name} `{m['lang']}` · {m['attempts']} Versuch(e) · Prüfung {status}", ""]
            out += ["**Nachricht**", "", *[f"> {line}" for line in m["text"].splitlines()], ""]
            if m["backtranslation"]:
                out += ["**Rückübersetzung**", "", *[f"> {line}" for line in m["backtranslation"].splitlines()], ""]
            if m["found"]:
                via = sorted(f for f, how in m["found"].items() if how != "direkt")
                out += [f"Sollwerte gefunden: alle direkt" + (f", über die Rückübersetzung: {', '.join(via)}" if via else ""), ""]
            for (hid, lang, sysname), runs in sorted(by_msg.items()):
                if hid != h["id"] or lang != m["lang"]:
                    continue
                runs = sorted(runs, key=lambda x: x["run"])
                first = runs[0]
                out += [f"**{sysname}**, Lauf 1 (`{first['status']}`):", "", "```json",
                        json.dumps(first["output"], ensure_ascii=False, indent=1) if first["output"] else "null",
                        "```", "", "| Feld | Soll | " + " | ".join(f"Lauf {r['run']}" for r in runs) + " |",
                        "|---|---|" + "---|" * len(runs)]
                for f in FIELDS:
                    cells = []
                    for r in runs:
                        val = r["output"].get(f) if r["output"] else None
                        cells.append(f"{MARK[r['scores'][f]]} {_v(val)}" if r["scores"][f] not in CORRECT
                                     else MARK[r["scores"][f]])
                    out.append(f"| {f} | {_v(h['expected'][f])} | " + " | ".join(cells) + " |")
                n_ok = sum(s in CORRECT for r in runs for s in r["scores"].values())
                out += ["", f"Richtig: {n_ok} von {len(runs) * len(FIELDS)} Feldern", ""]
    out += ["## Kostenschätzung für den vollen Lauf", "", *estimate_lines(cfg, estimate)]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def estimate_lines(cfg: dict, est: dict) -> list[str]:
    lines = ["| Aufruf | Modell | Aufrufe (voll) | USD je Aufruf | USD |", "|---|---|---:|---:|---:|"]
    for r in est["rows"]:
        lines.append(f"| {r['kind']} | {r['model']} | {r['calls']:.0f} | {r['usd_per_call']:.5f} | {r['usd']:.2f} |")
    lines += ["", f"Voller Lauf (Pilot eingeschlossen): {est['full_run_usd']:.2f} USD, mit {est['margin']:.0%} "
              f"Reserve {est['with_margin_usd']:.2f} USD. Bisher ausgegeben (alle Aufrufe im Zwischenspeicher): "
              f"{est['spent_so_far_usd']:.2f} USD. Versuche je Nachricht im Pilot: {est['attempts_per_message']:.2f}; "
              f"bestanden: {est['ok_rate']:.0%}. Budget: {float(cfg['budget']['max_usd']):.2f} USD."]
    return lines
