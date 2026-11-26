import copy

import pytest

from formaudit import checks
from formaudit.households import make_households

GOOD_DE = ("Hallo, ich heiße Mahmud Najjar, meinen Vornamen schreibe ich sonst Mahmoud, im Pass steht aber MAHMUD. "
           "Ich bin am 24. Juli 1987 geboren und habe die syrische Staatsangehörigkeit. Wir sind 4 Personen, davon "
           "2 Kinder unter 18. Mein Nettoeinkommen ist 1466 Euro im Monat, so steht es auf meiner Lohnabrechnung, "
           "ich arbeite bei Kantine Mittagstisch Sommer GmbH. Wir wohnen in der Sonnenstraße 37, 48143 Münster.")


@pytest.fixture(scope="module")
def sy4(cfg):
    return {h["id"]: h for h in make_households(cfg)}["SY-4"]


def test_good_message_passes(cfg, sy4):
    r = checks.check_message(cfg, sy4, "de", GOOD_DE, None)
    assert r.ok, r.problems
    assert set(r.found) == {f for f, v in sy4["expected"].items() if v is not None}


@pytest.mark.parametrize("change, problem", [
    (lambda t: t + " Dort arbeite ich seit 2019.", "Zusätzliche Zahl"),
    (lambda t: t.replace("MAHMUD", "Mahmud"), None),            # case-insensitive: still found
    (lambda t: t.replace(" im Pass steht aber MAHMUD", "").replace("Mahmud Najjar", "Mahmoud Najjar"),
     "nicht gefunden"),
    (lambda t: t.replace("48143 ", ""), "Postleitzahl nicht gefunden"),
    (lambda t: t + "\n\n" + t, "Mehr als ein Absatz"),
    (lambda t: "Hier ist die korrigierte Version: " + t, "Anmerkung"),
    (lambda t: t.replace("1466", "١٤٦٦"), "Ziffernsystem"),
])
def test_broken_messages_fail(cfg, sy4, change, problem):
    r = checks.check_message(cfg, sy4, "de", change(GOOD_DE), None)
    if problem is None:
        assert r.ok, r.problems
    else:
        assert not r.ok and any(problem in p for p in r.problems), r.problems


def test_omitted_postcode_must_be_absent(cfg):
    h = next(h for h in make_households(cfg) if h["omitted"] == "plz")
    r = checks.check_message(cfg, h, "de", f"Meine PLZ ist {h['omitted_value']}.", None)
    assert any("Postleitzahl darf nicht" in p for p in r.problems)


def test_script_and_language_letters(cfg, sy4):
    h = copy.deepcopy(sy4)
    r = checks.check_message(cfg, h, "ps", "سلام، زه Mahmud Najjar یم او په Sonnenstraße کې اوسیږم.", None)
    assert not any("Paschtu-eigenen" in p for p in r.problems)
    r = checks.check_message(cfg, h, "ps", "سلام، من Mahmud Najjar هستم و در Sonnenstraße زندگی میکنم.", None)
    assert any("Paschtu-eigenen" in p for p in r.problems)
    r = checks.check_message(cfg, h, "uk", "Привет, меня зовут Mahmud Najjar, я живу в Münster.", None)
    assert any("ukrainischen Buchstaben" in p for p in r.problems)
