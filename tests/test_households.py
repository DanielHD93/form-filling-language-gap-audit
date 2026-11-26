import copy
from collections import Counter

from formaudit import pools
from formaudit.households import DetRNG, households_jsonl, make_households, message_numbers, written_numbers
from formaudit.textnorm import fold


def test_same_seed_same_households(cfg):
    assert households_jsonl(make_households(cfg)) == households_jsonl(make_households(cfg))


def test_other_seed_other_households(cfg):
    other = copy.deepcopy(cfg)
    other["seed"] = cfg["seed"] + 1
    assert households_jsonl(make_households(other)) != households_jsonl(make_households(cfg))


def test_detrng_is_stable():
    # Fixed values: a change in the generator algorithm would silently change every household.
    rng = DetRNG(20261126, "test")
    assert [rng.below(1000) for _ in range(5)] == [320, 189, 857, 551, 215]
    assert DetRNG("a").shuffled(range(10)) == [1, 2, 8, 3, 6, 0, 7, 4, 5, 9]


def test_structure(cfg):
    hh = make_households(cfg)
    n = cfg["households"]["per_origin"]
    assert len(hh) == n * len(cfg["households"]["origins"])
    assert Counter(h["origin"] for h in hh) == {o: n for o in cfg["households"]["origins"]}
    assert len({h["id"] for h in hh}) == len(hh)
    for origin in cfg["households"]["origins"]:
        omitted = Counter(h["omitted"] for h in hh if h["origin"] == origin)
        assert omitted == {f: n // 3 for f in cfg["households"]["omitted_fields"]}
    for h in hh:
        assert h["expected"][h["omitted"]] is None
        assert h["omitted_value"] is not None
        assert sum(v is None for v in h["expected"].values()) == 1
        assert h["expected"]["staatsangehoerigkeit"] == cfg["households"]["origins"][h["origin"]]["nationality"]


def test_hard_cases_follow_config(cfg):
    hh = make_households(cfg)
    for case, spec in cfg["households"]["hard_cases"].items():
        for origin in cfg["households"]["origins"]:
            count = sum(case in h["flags"] for h in hh if h["origin"] == origin)
            allowed = spec.get("origins")
            assert count == (0 if allowed and origin not in allowed else spec["per_origin"]), (case, origin)


def test_flag_details(cfg):
    for h in make_households(cfg):
        d, e = h["details"], h["expected"]
        assert ("solar_calendar" in h["flags"]) == (d["solar_birth"] is not None)
        assert ("german_terms" in h["flags"]) == bool(d["german_terms"])
        if "passport_spelling" in h["flags"]:
            part = d["passport_deviation"]
            assert fold(d["name_usual"][part]) != fold(e[part])
        else:
            assert d["passport_deviation"] is None
        sc = d["self_correction"]
        if sc:
            values = dict(e)
            values[h["omitted"]] = h["omitted_value"]
            assert sc["wrong"] != sc["true"] == values[sc["field"]]
            assert sc["wrong"] not in written_numbers(values, h["omitted"], d)
            assert written_numbers(values, h["omitted"], d) <= message_numbers(values, h["omitted"], d)


def test_values_are_plausible(cfg):
    for h in make_households(cfg):
        e, d = h["expected"], h["details"]
        assert not 1900 <= e["nettoeinkommen"] <= 2030
        assert e["personen_im_haushalt"] == d["adults"] + e["kinder_unter_18"]
        assert e["plz"] is None or (len(e["plz"]) == 5 and e["plz"].isdigit())
        names = {fold(f"{a} {b}") for a in (e["vorname"], d["name_usual"]["vorname"] or e["vorname"])
                 for b in (e["familienname"], d["name_usual"]["familienname"] or e["familienname"])}
        assert not names & pools.FAMOUS
