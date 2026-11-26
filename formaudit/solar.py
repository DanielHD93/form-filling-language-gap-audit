"""Gregorian <-> Solar Hijri dates (persiantools, MIT) and the month names used in the messages.

Iran and Afghanistan use the same solar calendar (year starts at the March equinox); only the
month names differ. The conversion is tested against known date pairs in tests/test_solar.py.
"""

from __future__ import annotations

import datetime as dt

from persiantools.jdatetime import JalaliDate

from .pools import SOLAR_MONTHS


def to_solar(d: dt.date) -> tuple[int, int, int]:
    """Gregorian date -> (year, month, day) in the Solar Hijri calendar."""
    j = JalaliDate(d)
    return j.year, j.month, j.day


def to_gregorian(year: int, month: int, day: int) -> dt.date:
    """Solar Hijri (year, month, day) -> Gregorian date."""
    return JalaliDate(year, month, day).to_gregorian()


def naming_system(origin: str, lang: str) -> str:
    """Month names for a household: Iranian names for Iran, Afghan names for Afghanistan
    (Pashto month names in Pashto messages)."""
    if origin == "IR":
        return "iranian"
    if origin == "AF":
        return "pashto" if lang == "ps" else "afghan"
    raise ValueError(f"no solar month names for origin {origin}")


def month_names(origin: str, lang: str, month: int) -> dict[str, str]:
    """Native-script and Latin name of a solar month for the given household origin and language."""
    system = naming_system(origin, lang)
    names = SOLAR_MONTHS[system]
    out = {"system": system, "native": names["native"][month - 1], "latin": names["latin"][month - 1]}
    if "arabic" in names:
        out["arabic"] = names["arabic"][month - 1]
    return out
