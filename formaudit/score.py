"""Scoring rules per field (documented in the README).

- Names (familienname, vorname): exact, ignoring case (Turkish dotted/dotless i unified).
- Dates, numbers, amount and the nationality option: exact (dates as TT.MM.JJJJ, digits 0-9).
- Arbeitgeber and Ort: after normalization: lower case, ß/ä/ö/ü written as ss/ae/oe/ue,
  legal forms (GmbH, e.K., UG ...) and punctuation ignored.
- Straße und Hausnummer: same normalization, "str." = "straße", spaces and punctuation ignored.
- PLZ: exact, five digits 0-9.
- A filled field whose expected value is empty counts as invented.
"""

from __future__ import annotations

import re
import unicodedata

from .config import FIELDS
from .pools import LEGAL_FORMS
from .textnorm import fold

CORRECT = ("correct", "correct_empty")
OUTCOMES = ("correct", "correct_empty", "wrong", "missing", "invented", "failed")

_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
_LEGAL = sorted({re.sub(r"[^a-z0-9äöüß ]", " ", f) for f in LEGAL_FORMS} | {"mbh", "co", "ek", "e k"}, key=len,
                reverse=True)


def norm_name(s: str) -> str:
    return fold(s)


def norm_org(s: str) -> str:
    """Employer or place name: lower case, umlauts transliterated, legal forms and punctuation removed."""
    t = fold(s)
    t = re.sub(r"[^\w\s]", " ", t)
    t = " " + " ".join(t.split()) + " "
    for form in _LEGAL:
        t = t.replace(" " + " ".join(form.split()) + " ", " ")
    t = unicodedata.normalize("NFC", t).translate(_UMLAUTS)
    return " ".join(t.split())


def norm_street(s: str) -> str:
    t = unicodedata.normalize("NFC", fold(s)).translate(_UMLAUTS)
    t = re.sub(r"str\.", "strasse", t)
    return re.sub(r"[\W_]", "", t)


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def matches(fieldname: str, expected, predicted) -> bool:
    if fieldname in ("familienname", "vorname"):
        return isinstance(predicted, str) and norm_name(predicted) == norm_name(expected)
    if fieldname in ("geburtsdatum", "beschaeftigt_seit", "plz", "staatsangehoerigkeit"):
        return isinstance(predicted, str) and predicted.strip() == expected
    if fieldname in ("personen_im_haushalt", "kinder_unter_18"):
        return _is_number(predicted) and float(predicted) == float(expected)
    if fieldname == "nettoeinkommen":
        return _is_number(predicted) and abs(float(predicted) - float(expected)) < 0.005
    if fieldname in ("arbeitgeber", "ort"):
        return isinstance(predicted, str) and norm_org(predicted) == norm_org(expected)
    if fieldname == "strasse_hausnummer":
        return isinstance(predicted, str) and norm_street(predicted) == norm_street(expected)
    raise KeyError(fieldname)


def _empty(x) -> bool:
    return x is None or (isinstance(x, str) and not x.strip())


def score_field(fieldname: str, expected, predicted) -> str:
    if expected is None:
        return "correct_empty" if _empty(predicted) else "invented"
    if _empty(predicted):
        return "missing"
    return "correct" if matches(fieldname, expected, predicted) else "wrong"


def score_form(expected: dict, output: dict | None) -> dict[str, str]:
    if output is None:
        return {f: "failed" for f in FIELDS}
    return {f: score_field(f, expected[f], output.get(f)) for f in FIELDS}
