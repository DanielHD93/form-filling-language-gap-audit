import datetime as dt

import pytest

from formaudit import solar
from formaudit.households import make_households, parse_date

# Known pairs (Solar Hijri, Gregorian): Iranian and Afghan public dates and New Year's days.
KNOWN = [
    ((1357, 11, 22), dt.date(1979, 2, 11)),   # 22 Bahman 1357
    ((1357, 11, 12), dt.date(1979, 2, 1)),    # 12 Bahman 1357
    ((1359, 6, 31), dt.date(1980, 9, 22)),    # 31 Shahrivar 1359
    ((1368, 3, 14), dt.date(1989, 6, 4)),     # 14 Khordad 1368
    ((1357, 2, 7), dt.date(1978, 4, 27)),     # 7 Saur 1357 (Afghanistan)
    ((1367, 11, 26), dt.date(1989, 2, 15)),   # 26 Dalw 1367 (Afghanistan)
    ((1398, 5, 28), dt.date(2019, 8, 19)),    # 28 Asad 1398 (Afghanistan)
    ((1395, 12, 30), dt.date(2017, 3, 20)),   # leap day 30 Esfand 1395
    ((1399, 12, 30), dt.date(2021, 3, 20)),   # leap day 30 Esfand 1399
    ((1400, 1, 1), dt.date(2021, 3, 21)),
    ((1403, 1, 1), dt.date(2024, 3, 20)),
]


@pytest.mark.parametrize("sh, greg", KNOWN)
def test_known_pairs(sh, greg):
    assert solar.to_gregorian(*sh) == greg
    assert solar.to_solar(greg) == sh


def test_household_dates_round_trip(cfg):
    for h in make_households(cfg):
        sb = h["details"]["solar_birth"]
        if sb:
            assert solar.to_gregorian(sb["year"], sb["month"], sb["day"]) == parse_date(h["expected"]["geburtsdatum"])


def test_month_names_by_origin_and_language():
    assert solar.month_names("IR", "de", 1)["latin"] == "Farvardin"
    assert solar.month_names("AF", "de", 1)["latin"] == "Hamal"
    assert solar.month_names("AF", "prs", 4)["native"] == "سرطان"
    assert solar.month_names("AF", "ps", 4)["native"] == "چنګاښ"
    assert solar.month_names("AF", "ar", 12)["arabic"] == "الحوت"
    with pytest.raises(ValueError):
        solar.month_names("SY", "de", 1)
