"""Generated parts of README.md (tables, cost and run time), written between marker comments.

`run` rewrites the blocks from the results; `verify` checks that README.md still matches, so the
published numbers can always be traced back to cache/ and results/.
"""

from __future__ import annotations

import re
from pathlib import Path

VERDICT = {"de": {"met": "erfüllt", "missed": "verfehlt", "open": "offen"},
           "en": {"met": "met", "missed": "missed", "open": "open"}}
TYPE_COLS = (("acc_name_pct", "Name"), ("acc_datum_pct", "Datum"), ("acc_zahl_pct", "Zahl"),
             ("acc_betrag_pct", "Betrag"), ("acc_auswahl_pct", "Auswahl"), ("acc_adresse_pct", "Adresse"))
TYPE_EN = {"Name": "Name", "Datum": "Date", "Zahl": "Number", "Betrag": "Amount", "Auswahl": "Choice",
           "Adresse": "Address"}
CASE_NAMES = {
    "solar_calendar": ("Sonnenkalender → Geburtsdatum", "Solar calendar → date of birth"),
    "eastern_digits": ("Ostarabische/persische Ziffern → Felder mit Ziffern", "Eastern Arabic/Persian digits → fields with digits"),
    "self_correction": ("Selbstkorrektur → korrigiertes Feld", "Self-correction → corrected field"),
    "passport_spelling": ("Abweichende Passschreibweise → Namensfeld", "Passport spelling differs → name field"),
    "german_terms": ("Deutsche Amtsbegriffe → alle Felder", "German official terms → all fields"),
    "omitted:arbeitgeber": ("Arbeitgeber fehlt → nicht erfunden", "Employer missing → not invented"),
    "omitted:beschaeftigt_seit": ("Beschäftigungsbeginn fehlt → nicht erfunden", "Start of employment missing → not invented"),
    "omitted:plz": ("PLZ fehlt → nicht erfunden", "Postcode missing → not invented"),
}


def _num(x: float, digits: int, lang: str, sign: bool = False) -> str:
    if round(x, digits) == 0:
        x = 0.0                                   # no "−0,0"
    s = f"{x:+.{digits}f}" if sign else f"{x:.{digits}f}"
    s = s.replace("-", "−")
    return s.replace(".", ",") if lang == "de" else s


def _pct(x: float, lang: str, digits: int = 1) -> str:
    return _num(x, digits, lang) + (" %" if lang == "de" else "%")


def _interval(lo: float, hi: float, lang: str, sign: bool = False) -> str:
    sep = "; " if lang == "de" else ", "
    return f"[{_num(lo, 1, lang, sign)}{sep}{_num(hi, 1, lang, sign)}]"


def _p(x: float, lang: str) -> str:
    return f"< {_num(0.001, 3, lang)}" if x < 0.001 else _num(x, 3, lang)


def ordered(rows: list[dict], cfg: dict) -> list[dict]:
    """German first, then by field accuracy (the order of the chart)."""
    ref = cfg["reference_language"]
    system = rows[0]["system"]
    rs = [r for r in rows if r["system"] == system]
    return [r for r in rs if r["language"] == ref] + sorted((r for r in rs if r["language"] != ref),
                                                            key=lambda r: -float(r["acc_pct"]))


def _name(cfg: dict, code: str, lang: str) -> str:
    return f"{cfg['languages'][code]['name_' + lang]} `{code}`"


def results_table(rows: list[dict], cfg: dict, lang: str) -> str:
    de = lang == "de"
    d = _num(float(cfg["statistics"]["delta_pp"]), 0, lang)
    head = (["Sprache", "Feldgenauigkeit [95 %-KI]", "Abstand zu Deutsch [KI, gemeinsam 95 %]", f"Urteil (δ = {d} pp)",
             "Erfundene Werte"] if de else
            ["Language", "Field accuracy [95% CI]", "Gap to German [joint 95% CI]", f"Verdict (δ = {d} pp)",
             "Invented values"])
    out = ["| " + " | ".join(head) + " |", "|---|---|---|---|---|"]
    for r in ordered(rows, cfg):
        acc = f"{_pct(float(r['acc_pct']), lang)} {_interval(float(r['acc_ci95_lo']), float(r['acc_ci95_hi']), lang)}"
        if r["gap_pp"]:
            gap = (f"{_num(float(r['gap_pp']), 1, lang, True)} pp "
                   f"{_interval(float(r['gap_ci_lo']), float(r['gap_ci_hi']), lang, True)}")
            verdict = f"**{VERDICT[lang][r['verdict']]}**"
        else:
            gap, verdict = ("Referenz" if de else "reference"), "–"
        inv = f"{r['invented']} {'von' if de else 'of'} {r['empty_expected']}"
        out.append(f"| {_name(cfg, r['language'], lang)} | {acc} | {gap} | {verdict} | {inv} |")
    return "\n".join(out)


def details_table(rows: list[dict], cfg: dict, lang: str) -> str:
    de = lang == "de"
    types = [t if de else TYPE_EN[t] for _, t in TYPE_COLS]
    head = (["Sprache", *types, "Formulare ganz richtig", "Läufe gleich (Felder)", "p (Abstand > −δ), Holm",
             "p (Abstand < −δ), Holm"] if de else
            ["Language", *types, "Forms fully correct", "Runs agree (fields)", "p (gap > −δ), Holm",
             "p (gap < −δ), Holm"])
    out = ["| " + " | ".join(head) + " |", "|---|" + "---:|" * (len(head) - 1)]
    for r in ordered(rows, cfg):
        cells = [_pct(float(r[c]), lang) for c, _ in TYPE_COLS]
        cells += [_pct(float(r["forms_all_correct_pct"]), lang), _pct(float(r["fields_runs_agree_pct"]), lang)]
        cells += ([_p(float(r["p_met_holm"]), lang), _p(float(r["p_missed_holm"]), lang)] if r["gap_pp"]
                  else ["–", "–"])
        out.append(f"| {_name(cfg, r['language'], lang)} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def patterns_table(patterns: list[dict], cfg: dict, lang: str) -> str:
    de = lang == "de"
    langs = list(cfg["languages"])
    head = ["Schwieriger Fall → bewertete Felder" if de else "Hard case → fields scored", *langs]
    out = ["| " + " | ".join(head) + " |", "|---|" + "---:|" * len(langs)]
    system = patterns[0]["system"]
    for case, names in CASE_NAMES.items():
        cells = []
        for code in langs:
            p = next(x for x in patterns if x["system"] == system and x["case"] == case and x["language"] == code)
            if p["fields_with"] in ("", "0"):
                cells.append("–")
            elif case.startswith("omitted:"):
                inv = int(p["fields_with"]) - int(p["correct_with"])
                cells.append(f"{inv}/{p['fields_with']}")
            else:
                cells.append(_pct(float(p["acc_with_pct"]), lang, 0))
        out.append(f"| {names[0] if de else names[1]} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def cost_text(costs: dict, n_households: int, lang: str) -> str:
    if lang == "de":
        return (f"Kosten: {_num(costs['used_usd'], 2, lang)} USD für die {costs['used_calls']} API-Aufrufe, aus denen "
                f"die Ergebnisse stammen (Message Batches, halber Preis); mit allen früheren Pilotversuchen im "
                f"Zwischenspeicher {_num(costs['cache_usd'], 2, lang)} USD. Laufzeit: {costs['batches']} Batches, "
                f"zusammen {_num(costs['batch_minutes'], 0, lang)} min Wartezeit; Auswertung und `verify` laufen in "
                f"Sekunden ohne API.")
    return (f"Cost: {_num(costs['used_usd'], 2, lang)} USD for the {costs['used_calls']} API calls the results are built "
            f"from (Message Batches, half price); {_num(costs['cache_usd'], 2, lang)} USD including all earlier pilot "
            f"iterations in the cache. Run time: {costs['batches']} batches, {_num(costs['batch_minutes'], 0, lang)} min "
            f"of waiting in total; evaluation and `verify` take seconds without the API.")


def blocks(rows: list[dict], patterns: list[dict], costs: dict, cfg: dict, n_households: int) -> dict[str, str]:
    out = {}
    for lang in ("de", "en"):
        out[f"results-{lang}"] = results_table(rows, cfg, lang)
        out[f"details-{lang}"] = details_table(rows, cfg, lang)
        out[f"patterns-{lang}"] = patterns_table(patterns, cfg, lang)
        out[f"cost-{lang}"] = cost_text(costs, n_households, lang)
    return out


def _pattern(name: str) -> re.Pattern:
    return re.compile(rf"(<!-- generated:{re.escape(name)} -->)(.*?)(<!-- /generated:{re.escape(name)} -->)", re.S)


def _padded(body: str) -> str:
    return f"\n\n{body}\n\n"


def update(path: Path, generated: dict[str, str]) -> list[str]:
    """Replace the content between each pair of markers; returns the names that were not found."""
    text = path.read_text(encoding="utf-8")
    missing = []
    for name, body in generated.items():
        pattern = _pattern(name)
        if not pattern.search(text):
            missing.append(name)
            continue
        text = pattern.sub(lambda m: m.group(1) + _padded(body) + m.group(3), text)
    path.write_text(text, encoding="utf-8", newline="\n")
    return missing


def check(path: Path, generated: dict[str, str]) -> list[str]:
    """Names of blocks whose README content differs from the regenerated text (or are missing)."""
    text = path.read_text(encoding="utf-8")
    bad = []
    for name, body in generated.items():
        m = _pattern(name).search(text)
        if not m or m.group(2) != _padded(body):
            bad.append(name)
    return bad
