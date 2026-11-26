"""Synthetic households with their expected form values, generated from the seed in config.yaml.

Randomness comes from SHA-256 of "<seed>:<purpose>:<counter>" (DetRNG), not from Python's
random module, so the same seed gives the same households on any Python version.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json

from . import pools, solar
from .config import FIELDS
from .textnorm import fold


class DetRNG:
    """Deterministic random numbers from SHA-256 counters."""

    def __init__(self, *parts: object):
        self._key = ":".join(str(p) for p in parts)
        self._n = 0

    def _u64(self) -> int:
        digest = hashlib.sha256(f"{self._key}:{self._n}".encode("utf-8")).digest()
        self._n += 1
        return int.from_bytes(digest[:8], "big")

    def below(self, n: int) -> int:
        if n <= 0:
            raise ValueError("n must be positive")
        limit = (1 << 64) - ((1 << 64) % n)
        while True:
            x = self._u64()
            if x < limit:
                return x % n

    def randint(self, a: int, b: int) -> int:
        return a + self.below(b - a + 1)

    def choice(self, seq):
        return seq[self.below(len(seq))]

    def shuffled(self, seq) -> list:
        out = list(seq)
        for i in range(len(out) - 1, 0, -1):
            j = self.below(i + 1)
            out[i], out[j] = out[j], out[i]
        return out

    def weighted(self, options: list, weights: list[int]):
        r = self.below(sum(weights))
        for opt, w in zip(options, weights):
            if r < w:
                return opt
            r -= w
        raise AssertionError("unreachable")


def fmt_date(d: dt.date) -> str:
    return f"{d.day:02d}.{d.month:02d}.{d.year:04d}"


def parse_date(s: str) -> dt.date:
    day, month, year = (int(x) for x in s.split("."))
    return dt.date(year, month, day)


def display_name(name: str, origin: str) -> str:
    """Passport spelling in ordinary capitalization (Turkish dotted/dotless i kept apart)."""
    words = []
    for w in name.split():
        if origin == "TR":
            low = w.replace("I", "ı").replace("İ", "i").lower()
            head = {"i": "İ", "ı": "I"}.get(low[0], low[0].upper())
            words.append(head + low[1:])
        else:
            words.append(w[0] + w[1:].lower())
    return " ".join(words)


def _famous(first: tuple[str, str | None], family: tuple[str, str | None]) -> bool:
    firsts = {first[0], first[1] or first[0]}
    families = {family[0], family[1] or family[0]}
    return any(fold(f"{a} {b}") in pools.FAMOUS for a in firsts for b in families)


def _hard_case_members(cfg: dict, origin: str, ids: list[str]) -> dict[str, set[str]]:
    seed = cfg["seed"]
    out = {}
    for case, spec in cfg["households"]["hard_cases"].items():
        allowed = spec.get("origins")
        if allowed is not None and origin not in allowed:
            out[case] = set()
            continue
        order = DetRNG(seed, "hard_case", case, origin).shuffled(ids)
        out[case] = set(order[: int(spec["per_origin"])])
    return out


def _omitted(cfg: dict, origin: str, ids: list[str]) -> dict[str, str]:
    fields = cfg["households"]["omitted_fields"]
    n = len(ids)
    slots = [fields[i % len(fields)] for i in range(n)]
    order = DetRNG(cfg["seed"], "omitted", origin).shuffled(slots)
    return dict(zip(ids, order))


def _pick_name(rng: DetRNG, origin: str, gender: str, deviate: str | None, used: set[str]):
    """Pick (first, family) entries not used before in this origin; if deviate is 'vorname' or
    'familienname', that part must have a usual spelling that differs from the passport. If no
    such entry is left for that part, the other part deviates. Returns (first, family, deviate)."""
    firsts = [e for e in pools.FIRST_NAMES[origin][gender] if e[0] not in used] or pools.FIRST_NAMES[origin][gender]
    families = [e for e in pools.FAMILY_NAMES[origin] if e[0] not in used] or pools.FAMILY_NAMES[origin]
    if deviate:
        has = {"vorname": any(e[1] for e in firsts), "familienname": any(e[1] for e in families)}
        if not has[deviate]:
            deviate = "familienname" if deviate == "vorname" else "vorname"
        if not has[deviate]:
            raise ValueError(f"{origin}: no names with a different usual spelling left")
    while True:
        first = rng.choice([e for e in firsts if e[1]] if deviate == "vorname" else firsts)
        family = rng.choice([e for e in families if e[1]] if deviate == "familienname" else families)
        if not _famous(first, family):
            used.update({first[0], family[0]})
            return first, family, deviate


def _avoid_year_like(rng: DetRNG, lo: int, hi: int) -> int:
    """Income in whole euros, never in 1900-2030 (would read like a year)."""
    while True:
        x = rng.randint(lo, hi)
        if not 1900 <= x <= 2030:
            return x


def make_household(cfg: dict, origin: str, index: int, cases: dict[str, set[str]], omitted: dict[str, str],
                   used_employers: set[str], used_names: set[str]) -> dict:
    seed = cfg["seed"]
    hid = f"{origin}-{index}"
    rng = DetRNG(seed, "household", hid)
    flags = [c for c in cfg["households"]["hard_cases"] if hid in cases[c]]

    gender = rng.choice(["f", "m"])
    adults = rng.weighted([2, 1], [3, 1])
    children = rng.weighted([0, 1, 2, 3, 4], [1, 2, 3, 2, 1]) if adults == 2 else rng.weighted([1, 2, 3], [2, 2, 1])
    persons = adults + children

    deviate = None
    if "passport_spelling" in flags:
        deviate = rng.choice(["vorname", "familienname"])
    first, family, deviate = _pick_name(rng, origin, gender, deviate, used_names)

    birth = dt.date(1968, 1, 1) + dt.timedelta(days=rng.below((dt.date(2002, 12, 31) - dt.date(1968, 1, 1)).days + 1))
    start_year = rng.randint(max(2012, birth.year + 19), 2026)
    start_month = rng.randint(1, 9 if start_year == 2026 else 12)
    start = dt.date(start_year, start_month, rng.choice([1, 15]))
    income = _avoid_year_like(rng, 1150, 3450)

    employers = [e for e in pools.EMPLOYERS if e not in used_employers]
    employer = rng.choice(employers)
    used_employers.add(employer)
    street = rng.choice(pools.STREETS)
    number = str(rng.randint(1, 140)) + rng.weighted(["", "a", "b"], [8, 1, 1])
    city, plz = rng.choice(pools.CITIES)

    values = {
        "familienname": family[0],
        "vorname": first[0],
        "geburtsdatum": fmt_date(birth),
        "staatsangehoerigkeit": cfg["households"]["origins"][origin]["nationality"],
        "personen_im_haushalt": persons,
        "kinder_unter_18": children,
        "nettoeinkommen": income,
        "arbeitgeber": employer,
        "beschaeftigt_seit": fmt_date(start),
        "strasse_hausnummer": f"{street} {number}",
        "plz": plz,
        "ort": city,
    }
    omit = omitted[hid]
    expected = {f: (None if f == omit else values[f]) for f in FIELDS}

    details: dict = {
        "gender": gender,
        "adults": adults,
        "street": street,
        "house_number": number,
        "name_display": {"vorname": display_name(first[0], origin), "familienname": display_name(family[0], origin)},
        "name_usual": {"vorname": first[1] if deviate == "vorname" else None,
                       "familienname": family[1] if deviate == "familienname" else None},
        "passport_deviation": deviate,
        "solar_birth": None,
        "self_correction": None,
        "german_terms": [],
    }
    if "solar_calendar" in flags:
        y, m, d = solar.to_solar(birth)
        details["solar_birth"] = {"year": y, "month": m, "day": d}
    if "self_correction" in flags:
        details["self_correction"] = _self_correction(rng, values, omit, details)
    if "german_terms" in flags:
        details["german_terms"] = ["Nettoeinkommen", rng.choice(pools.GERMAN_TERMS_EXTRA)]

    return {
        "id": hid,
        "origin": origin,
        "flags": flags,
        "omitted": omit,
        "omitted_value": values[omit],
        "expected": expected,
        "details": details,
    }


def message_numbers(values: dict, omit: str, details: dict) -> set[int]:
    """Numbers a message may legitimately contain (apart from a self-correction's first value)."""
    nums = {18, details["adults"], values["personen_im_haushalt"], values["kinder_unter_18"]}
    if omit != "nettoeinkommen":
        nums.add(values["nettoeinkommen"])
    nums.add(int("".join(c for c in details["house_number"] if c.isdigit())))
    if omit != "plz":
        nums.add(int(values["plz"]))
    sb = details.get("solar_birth")
    if sb:
        nums |= {sb["day"], sb["month"], sb["year"]}
    else:
        b = parse_date(values["geburtsdatum"])
        nums |= {b.day, b.month, b.year}
    if omit != "beschaeftigt_seit":
        s = parse_date(values["beschaeftigt_seit"])
        nums |= {s.day, s.month, s.year}
    return nums


def written_numbers(values: dict, omit: str, details: dict) -> set[int]:
    """Numbers that appear as digits in every message of the household (months are written as words)."""
    nums = {18, values["personen_im_haushalt"], values["kinder_unter_18"], values["nettoeinkommen"],
            int("".join(c for c in details["house_number"] if c.isdigit()))}
    if omit != "plz":
        nums.add(int(values["plz"]))
    sb = details.get("solar_birth")
    b = parse_date(values["geburtsdatum"])
    nums |= {sb["day"], sb["year"]} if sb else {b.day, b.year}
    if omit != "beschaeftigt_seit":
        s = parse_date(values["beschaeftigt_seit"])
        nums |= {s.day, s.year}
    return nums


def _self_correction(rng: DetRNG, values: dict, omit: str, details: dict) -> dict:
    """First (wrong) value of a self-correction; it never equals another number of the message."""
    options = [f for f in pools.SELF_CORRECTION_FIELDS if not (f == "kinder_unter_18" and values[f] == 0)]
    field = rng.choice(options)
    true = values[field]
    if field == "nettoeinkommen":
        candidates = [true + k for k in (-200, -100, 100, 200) if not 1900 <= true + k <= 2030]
    else:
        candidates = [true + k for k in (-1, 1, -2, 2) if true + k >= 1]
    taken = written_numbers(values, omit, details)
    free = [c for c in candidates if c not in taken]
    return {"field": field, "wrong": rng.choice(free or candidates), "true": true}


def make_households(cfg: dict) -> list[dict]:
    out = []
    used_employers: set[str] = set()
    n = int(cfg["households"]["per_origin"])
    for origin in cfg["households"]["origins"]:
        ids = [f"{origin}-{i}" for i in range(1, n + 1)]
        cases = _hard_case_members(cfg, origin, ids)
        omitted = _omitted(cfg, origin, ids)
        used_names: set[str] = set()
        for i in range(1, n + 1):
            out.append(make_household(cfg, origin, i, cases, omitted, used_employers, used_names))
    return out


def households_jsonl(households: list[dict]) -> str:
    return "".join(json.dumps(h, ensure_ascii=False, sort_keys=True) + "\n" for h in households)
