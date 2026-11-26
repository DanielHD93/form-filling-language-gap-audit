import copy

import pytest

from formaudit.config import FIELDS
from formaudit.evaluate import evaluate
from formaudit.households import make_households


def _data(cfg, wrong_share: dict[str, float], invent: set[str] = frozenset(), disagree: set[str] = frozenset()):
    """Synthetic run: in language L, the first wrong_share[L] of the households get 3 wrong fields per run."""
    households = make_households(cfg)
    messages, extractions = [], []
    for j, h in enumerate(households):
        for lang in cfg["languages"]:
            messages.append({"household": h["id"], "lang": lang, "ok": True, "attempts": 1, "backtranslation": None})
            bad = j < round(wrong_share.get(lang, 0.0) * len(households))
            for run in (1, 2, 3):
                output = dict(h["expected"])
                scores = {f: ("correct_empty" if h["expected"][f] is None else "correct") for f in FIELDS}
                if bad:
                    for f in ("familienname", "vorname", "ort"):
                        scores[f] = "wrong"
                        output[f] = "X"
                if lang in invent:
                    scores[h["omitted"]] = "invented"
                    output[h["omitted"]] = "erfunden"
                if lang in disagree and run == 2:
                    output = dict(output, ort=output["ort"] + " ")
                extractions.append({"system": "haiku", "household": h["id"], "lang": lang, "run": run,
                                    "status": "ok", "output": output, "scores": scores})
    return households, messages, extractions


@pytest.fixture(scope="module")
def small_cfg(cfg):
    c = copy.deepcopy(cfg)
    c["statistics"]["bootstrap_reps"] = 400
    return c


def test_equal_languages_meet_delta(small_cfg):
    rows, _ = evaluate(small_cfg, *_data(small_cfg, {}))
    for r in rows:
        assert float(r["acc_pct"]) == 100.0
        if r["language"] != "de":
            assert float(r["gap_pp"]) == 0.0 and r["verdict"] == "met"


def test_gap_is_language_minus_german_and_worse_languages_miss(small_cfg):
    rows, _ = evaluate(small_cfg, *_data(small_cfg, {"ps": 1.0, "de": 0.0}))
    ps = next(r for r in rows if r["language"] == "ps")
    assert float(ps["acc_pct"]) == pytest.approx(75.0)          # 3 of 12 fields wrong everywhere
    assert float(ps["gap_pp"]) == pytest.approx(-25.0)          # negative = worse than German
    assert float(ps["gap_ci_hi"]) < -5 and ps["verdict"] == "missed"
    assert float(ps["p_missed_holm"]) < 0.05


def test_better_than_german_is_met(small_cfg):
    rows, _ = evaluate(small_cfg, *_data(small_cfg, {"de": 0.5}))
    en = next(r for r in rows if r["language"] == "en")
    assert float(en["gap_pp"]) > 0 and en["verdict"] == "met"


def test_small_gap_with_wide_interval_is_open(small_cfg):
    rows, _ = evaluate(small_cfg, *_data(small_cfg, {"tr": 0.2}))
    tr = next(r for r in rows if r["language"] == "tr")
    assert float(tr["gap_ci_lo"]) < -5 < float(tr["gap_ci_hi"])
    assert tr["verdict"] == "open"


def test_invented_values_and_run_agreement(small_cfg):
    rows, _ = evaluate(small_cfg, *_data(small_cfg, {}, invent={"ar"}, disagree={"uk"}))
    ar = next(r for r in rows if r["language"] == "ar")
    uk = next(r for r in rows if r["language"] == "uk")
    assert ar["invented"] == ar["empty_expected"] == str(36 * 3)
    assert float(ar["invented_pct"]) == 100.0
    assert float(uk["forms_runs_agree_pct"]) == 0.0
    assert float(uk["fields_runs_agree_pct"]) == pytest.approx(100 * 11 / 12)
