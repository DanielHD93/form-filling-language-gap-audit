"""From scored form fillings to the per-language summary and the error patterns.

Field accuracy = correct fields / all fields, over the three runs (a field whose expected value is
empty is correct when it stays empty). The bootstrap resamples households: a drawn household
brings all its languages, fields and runs along (stats.py, identical to the companion ASR audit,
where sentence IDs play the role the households play here).

Gap to German = accuracy of the language minus accuracy of German, in percentage points, over the
households whose messages passed the checks in both languages. Verdict against delta on the
shortfall (German minus language): met = interval entirely below delta (the language is at most
delta worse), missed = entirely above, open = the interval contains delta. In terms of the gap:
met = interval entirely above -delta.
"""

from __future__ import annotations

import json

import numpy as np

from . import stats
from .config import FIELDS, FIELD_TYPES, TYPES, active_systems, comparison_languages
from .score import CORRECT

SUMMARY_COLUMNS = (
    "system", "model", "language", "households", "messages_ok", "messages_failed", "runs", "forms", "fields",
    "acc_pct", "acc_ci95_lo", "acc_ci95_hi",
    "gap_pp", "gap_ci_lo", "gap_ci_hi", "gap_ci_level", "delta_pp", "verdict",
    "p_met", "p_met_holm", "p_missed", "p_missed_holm",
    "acc_name_pct", "acc_datum_pct", "acc_zahl_pct", "acc_betrag_pct", "acc_auswahl_pct", "acc_adresse_pct",
    "invented", "empty_expected", "invented_pct", "invented_ci95_lo", "invented_ci95_hi",
    "forms_all_correct", "forms_all_correct_pct", "fields_runs_agree_pct", "forms_runs_agree_pct",
    "failed_outputs", "attempts_mean", "rewritten", "backtranslated",
)
PATTERN_COLUMNS = (
    "system", "case", "target", "language", "messages_with", "fields_with", "correct_with", "acc_with_pct",
    "invented_with", "failed_with", "messages_without", "fields_without", "correct_without", "acc_without_pct",
)
DIGIT_FIELDS = ("geburtsdatum", "personen_im_haushalt", "kinder_unter_18", "nettoeinkommen", "beschaeftigt_seit",
                "strasse_hausnummer", "plz")
CASES = ("solar_calendar", "eastern_digits", "self_correction", "passport_spelling", "german_terms")


def _f(x: float, digits: int = 4) -> str:
    return f"{x:.{digits}f}"


def _pct(num: float, den: float) -> float:
    return 100.0 * num / den if den else float("nan")


def case_targets(case: str, h: dict) -> tuple[str, list[str]]:
    """(description, fields) a hard case is expected to affect."""
    d = h["details"]
    if case == "solar_calendar":
        return "geburtsdatum", ["geburtsdatum"]
    if case == "eastern_digits":
        return "fields with digits", list(DIGIT_FIELDS)
    if case == "self_correction":
        return "corrected field", [d["self_correction"]["field"]] if d["self_correction"] else []
    if case == "passport_spelling":
        return "name field with the passport spelling", [d["passport_deviation"]] if d["passport_deviation"] else []
    if case == "german_terms":
        return "all fields", list(FIELDS)
    raise KeyError(case)


class SystemData:
    """Scores of one system, arranged by language and household."""

    def __init__(self, cfg: dict, system: dict, households: list[dict], messages: list[dict], extractions: list[dict]):
        self.cfg, self.system = cfg, system
        self.langs = list(cfg["languages"])
        self.hids = [h["id"] for h in households]
        self.by_h = {h["id"]: h for h in households}
        self.msg = {(m["household"], m["lang"]): m for m in messages}
        self.runs: dict[tuple[str, str], list[dict]] = {}
        for x in extractions:
            if x["system"] == system["name"]:
                self.runs.setdefault((x["household"], x["lang"]), []).append(x)
        for v in self.runs.values():
            v.sort(key=lambda x: x["run"])
        self.n_runs = int(system["runs"])

    def ok(self, hid: str, lang: str) -> bool:
        return self.msg[(hid, lang)]["ok"]

    def matrix(self, count) -> tuple[np.ndarray, np.ndarray]:
        """count(h, runs) -> (numerator, denominator) per household; arrays of shape (languages, households)."""
        num = np.zeros((len(self.langs), len(self.hids)), dtype=np.int64)
        den = np.zeros_like(num)
        for i, lang in enumerate(self.langs):
            for j, hid in enumerate(self.hids):
                if self.ok(hid, lang):
                    num[i, j], den[i, j] = count(self.by_h[hid], self.runs.get((hid, lang), []))
        return num, den


def _correct(fields=FIELDS):
    def count(h, runs):
        return sum(r["scores"][f] in CORRECT for r in runs for f in fields), len(runs) * len(fields)
    return count


def _invented(h, runs):
    empty = [f for f in FIELDS if h["expected"][f] is None]
    return sum(r["scores"][f] == "invented" for r in runs for f in empty), len(runs) * len(empty)


def _value(r: dict, f: str) -> str:
    return json.dumps(r["output"].get(f) if r["output"] else None, ensure_ascii=False, sort_keys=True)


def summarize_system(cfg: dict, data: SystemData, idx: np.ndarray) -> list[dict]:
    st = cfg["statistics"]
    delta = float(st["delta_pp"])
    ref = cfg["reference_language"]
    comps = comparison_languages(cfg)
    level = stats.bonferroni_level(float(st["alpha"]), len(comps))
    langs = data.langs
    r = langs.index(ref)

    correct, total = data.matrix(_correct())
    valid = total > 0
    boot = stats.resampled_rates(correct, np.maximum(total, 0), idx) * 100.0
    inv, empty = data.matrix(_invented)
    boot_inv = stats.resampled_rates(inv, empty, idx) * 100.0

    res: dict[str, dict] = {}
    for i, lang in enumerate(langs):
        acc = _pct(correct[i].sum(), total[i].sum())
        lo, hi = stats.percentile_interval(boot[i], 0.95)
        out = {"acc": acc, "lo": lo, "hi": hi}
        if lang != ref:
            mask = valid[i]
            c_de, t_de = correct[r] * mask, total[r] * mask
            ref_acc = _pct(c_de.sum(), t_de.sum())
            ref_boot = stats.resampled_rates(c_de[None, :], t_de[None, :], idx)[0] * 100.0
            shortfall = ref_boot - boot[i]
            slo, shi = stats.percentile_interval(shortfall, level)
            out.update(gap=acc - ref_acc, glo=-shi, ghi=-slo, verdict=stats.verdict(slo, shi, delta),
                       p_met=stats.p_gap_below(shortfall, delta), p_missed=stats.p_gap_above(shortfall, delta))
        res[lang] = out
    for key in ("p_met", "p_missed"):
        for lang, adj in zip(comps, stats.holm([res[l][key] for l in comps])):
            res[lang][key + "_holm"] = adj

    rows = []
    for i, lang in enumerate(langs):
        oks = [hid for hid in data.hids if data.ok(hid, lang)]
        runs = [data.runs.get((hid, lang), []) for hid in oks]
        flat = [x for rs in runs for x in rs]
        msgs = [data.msg[(hid, lang)] for hid in data.hids]
        by_type = {}
        for t in TYPES:
            fs = [f for f in FIELDS if FIELD_TYPES[f] == t]
            c, n = data.matrix(_correct(fs))
            by_type[t] = _pct(c[i].sum(), n[i].sum())
        all_ok = sum(all(s in CORRECT for s in x["scores"].values()) for x in flat)
        agree_fields = sum(len({_value(x, f) for x in rs}) == 1 for rs in runs for f in FIELDS)
        agree_forms = sum(len({json.dumps(x["output"], ensure_ascii=False, sort_keys=True) for x in rs}) == 1
                          for rs in runs)
        lo_i, hi_i = stats.percentile_interval(boot_inv[i], 0.95)
        e = res[lang]
        row = {k: "" for k in SUMMARY_COLUMNS}
        row.update({
            "system": data.system["name"], "model": data.system["model"], "language": lang,
            "households": str(len(oks)), "messages_ok": str(len(oks)), "messages_failed": str(len(data.hids) - len(oks)),
            "runs": str(data.n_runs), "forms": str(len(flat)), "fields": str(int(total[i].sum())),
            "acc_pct": _f(e["acc"]), "acc_ci95_lo": _f(e["lo"]), "acc_ci95_hi": _f(e["hi"]),
            "gap_ci_level": _f(level, 6), "delta_pp": _f(delta, 2),
            "invented": str(int(inv[i].sum())), "empty_expected": str(int(empty[i].sum())),
            "invented_pct": _f(_pct(inv[i].sum(), empty[i].sum())), "invented_ci95_lo": _f(lo_i),
            "invented_ci95_hi": _f(hi_i),
            "forms_all_correct": str(all_ok), "forms_all_correct_pct": _f(_pct(all_ok, len(flat))),
            "fields_runs_agree_pct": _f(_pct(agree_fields, len(runs) * len(FIELDS))),
            "forms_runs_agree_pct": _f(_pct(agree_forms, len(runs))),
            "failed_outputs": str(sum(x["status"] != "ok" for x in flat)),
            "attempts_mean": _f(sum(m["attempts"] for m in msgs) / len(msgs), 3),
            "rewritten": str(sum(m["attempts"] > 1 for m in msgs)),
            "backtranslated": str(sum(m["backtranslation"] is not None for m in msgs)),
        })
        for t, col in zip(TYPES, ("acc_name_pct", "acc_datum_pct", "acc_zahl_pct", "acc_betrag_pct",
                                  "acc_auswahl_pct", "acc_adresse_pct")):
            row[col] = _f(by_type[t])
        if lang != ref:
            row.update({"gap_pp": _f(e["gap"]), "gap_ci_lo": _f(e["glo"]), "gap_ci_hi": _f(e["ghi"]),
                        "verdict": e["verdict"], "p_met": _f(e["p_met"], 6), "p_met_holm": _f(e["p_met_holm"], 6),
                        "p_missed": _f(e["p_missed"], 6), "p_missed_holm": _f(e["p_missed_holm"], 6)})
        rows.append({k: row[k] for k in SUMMARY_COLUMNS})
    return rows


def patterns_system(cfg: dict, data: SystemData) -> list[dict]:
    """Accuracy on the fields a hard case targets, messages with the case vs. without it (descriptive)."""
    from .generate import flags_applied
    out = []
    groups = [(case, None) for case in CASES] + [(f"omitted:{f}", f) for f in cfg["households"]["omitted_fields"]]
    for case, omitted in groups:
        for lang in data.langs:
            acc = {True: [0, 0, 0, 0, 0], False: [0, 0, 0, 0, 0]}   # messages, fields, correct, invented, failed
            target = ""
            for hid in data.hids:
                if not data.ok(hid, lang):
                    continue
                h = data.by_h[hid]
                if omitted:
                    target, fields = omitted, [omitted]
                    has = h["omitted"] == omitted
                else:
                    has = case in flags_applied(cfg, h, lang)
                    if has:
                        target, fields = case_targets(case, h)
                    else:
                        fields = {"solar_calendar": ["geburtsdatum"], "eastern_digits": list(DIGIT_FIELDS),
                                  "german_terms": list(FIELDS)}.get(case, [])
                if not fields:
                    continue
                runs = data.runs.get((hid, lang), [])
                a = acc[has]
                a[0] += 1
                a[1] += len(runs) * len(fields)
                a[2] += sum(r["scores"][f] in CORRECT for r in runs for f in fields)
                a[3] += sum(r["scores"][f] == "invented" for r in runs for f in fields)
                a[4] += sum(r["scores"][f] == "failed" for r in runs for f in fields)
            if not target:
                target = {"solar_calendar": "geburtsdatum", "eastern_digits": "fields with digits",
                          "self_correction": "corrected field", "passport_spelling": "name field with the passport spelling",
                          "german_terms": "all fields"}.get(case, omitted or "")
            w, wo = acc[True], acc[False]
            out.append({
                "system": data.system["name"], "case": case, "target": target, "language": lang,
                "messages_with": str(w[0]), "fields_with": str(w[1]), "correct_with": str(w[2]),
                "acc_with_pct": _f(_pct(w[2], w[1])) if w[1] else "",
                "invented_with": str(w[3]), "failed_with": str(w[4]),
                "messages_without": str(wo[0]), "fields_without": str(wo[1]), "correct_without": str(wo[2]),
                "acc_without_pct": _f(_pct(wo[2], wo[1])) if wo[1] else "",
            })
    return out


def evaluate(cfg: dict, households: list[dict], messages: list[dict], extractions: list[dict]
             ) -> tuple[list[dict], list[dict]]:
    st = cfg["statistics"]
    idx = stats.bootstrap_indices(len(households), int(st["bootstrap_reps"]), int(st["seed"]))
    rows, patterns = [], []
    for system in active_systems(cfg):
        data = SystemData(cfg, system, households, messages, extractions)
        rows += summarize_system(cfg, data, idx)
        patterns += patterns_system(cfg, data)
    return rows, patterns
