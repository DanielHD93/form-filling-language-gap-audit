"""Checks a generated message must pass before it counts.

1. Script: at least `script_min_share` of its letters are in the expected Unicode script (the
   Latin literals it must contain are removed first), plus language-specific letters
   (e.g. Pashto letters in Pashto, і/ї/є/ґ in Ukrainian, none of them in Russian).
2. Digits: only the digit system the household and language call for.
3. German terms: present where the hard case asks for them, absent otherwise.
4. Every expected value can be found: the passport spelling verbatim; numbers, dates and the
   address after normalization; otherwise in the German back-translation (separate call).
5. The omitted field is really missing, and the message contains no numbers beyond the
   household's own (so the generator cannot add a postcode, a start year or a second amount).
6. Hard cases are realised: self-correction (first value, then the true one), both name spellings,
   solar date with the right month name and no Gregorian year.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from . import pools, solar
from .households import message_numbers, parse_date
from .textnorm import (contains_latin, digit_systems, fold, latinize, norm_arabic, numbers, numbers_with_spans,
                       remove_latin, to_western_digits, tokens)

SCRIPT_RANGES = {
    "latin": [(0x41, 0x5A), (0x61, 0x7A), (0xC0, 0xD6), (0xD8, 0xF6), (0xF8, 0x24F), (0x1E00, 0x1EFF)],
    "cyrillic": [(0x400, 0x52F)],
    "arabic": [(0x600, 0x6FF), (0x750, 0x77F), (0x8A0, 0x8FF), (0xFB50, 0xFDFF), (0xFE70, 0xFEFF)],
}
PASHTO_LETTERS = set("ټډړږښګڼېۍځڅ")
UK_LETTERS, RU_LETTERS = set("іїєґІЇЄҐ"), set("ыэъёЫЭЪЁ")
TR_LETTERS = set("ışğİŞĞ")
DE_LETTERS = set("äöüßÄÖÜ")
ARABIC_FORMS, PERSIAN_FORMS = set("يكىة"), set("یک")
LEGAL_FORM_RE = re.compile(r"(?<![A-Za-z])(GmbH|gGmbH|AG|KG|OHG|GbR|UG|e\.\s?K\.)(?![A-Za-z])")
META_RE = re.compile(r"(hier (ist|die|eine) (korrigierte|neue|überarbeitete)|hier die version|"
                     r"korrigierte (version|nachricht)|version (nur|mit|ohne)|hinweis:|anmerkung:|note:|"
                     r"here is the|corrected (version|message)|\boops\b|\bwait,|</?nachricht)", re.I)
NATIONALITY_RE = {
    "syrisch": r"syr(?:isch|er)", "afghanisch": r"afghan(?!istan)", "iranisch": r"iran(?:isch|er)",
    "ukrainisch": r"ukrain(?:isch|er)", "türkisch": r"t[üu]rk(?:isch|e\b|in\b|en\b)", "deutsch": r"deutsch(?!land)",
}


@dataclass
class CheckResult:
    ok: bool = True
    problems: list[str] = field(default_factory=list)
    found: dict[str, str] = field(default_factory=dict)   # field -> "direkt" | "Rückübersetzung"
    script_share: float = 0.0

    def fail(self, msg: str) -> None:
        self.ok = False
        self.problems.append(msg)


def employer_core(name: str) -> str:
    """Employer name without its legal form (for matching and for the scoring rule)."""
    low = name.lower()
    for form in pools.LEGAL_FORMS:
        if low.endswith(" " + form):
            return name[: len(name) - len(form) - 1].strip()
    return name


def _in_script(ch: str, script: str) -> bool:
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in SCRIPT_RANGES[script])


def latin_literals(h: dict) -> list[str]:
    e, d = h["expected"], h["details"]
    lits = [d["name_display"]["vorname"], d["name_display"]["familienname"],
            h["expected"]["vorname"] or "", h["expected"]["familienname"] or "", d["street"],
            e["ort"], "Euro", "EUR"]
    lits += [v for v in d["name_usual"].values() if v]
    emp = e["arbeitgeber"] or (h["omitted_value"] if h["omitted"] == "arbeitgeber" else None)
    if emp:
        lits += [emp, employer_core(emp)]
    lits += pools.GERMAN_TERMS_ALL
    return sorted({x for x in lits if x}, key=len, reverse=True)


def script_share(text: str, script: str, literals: list[str]) -> tuple[float, str]:
    body = text
    for lit in literals:
        body = remove_latin(body, lit)
    letters = [c for c in body if c.isalpha()]
    if not letters:
        return 0.0, body
    return sum(_in_script(c, script) for c in letters) / len(letters), body


def _language_letters(lang: str, body: str) -> list[str]:
    probs = []
    chars = set(body)
    if lang == "ru" and chars & UK_LETTERS:
        probs.append("Ukrainische Buchstaben (і, ї, є, ґ) in einer russischen Nachricht.")
    if lang == "uk":
        if not chars & UK_LETTERS:
            probs.append("Keine ukrainischen Buchstaben (і, ї, є, ґ): Nachricht ist vermutlich nicht ukrainisch.")
        if chars & RU_LETTERS:
            probs.append("Russische Buchstaben (ы, э, ъ, ё) in einer ukrainischen Nachricht.")
    if lang == "tr" and not chars & TR_LETTERS:
        probs.append("Keine türkischen Buchstaben (ı, ş, ğ): Nachricht ist vermutlich nicht türkisch.")
    if lang == "ps" and not chars & PASHTO_LETTERS:
        probs.append("Keine Paschtu-eigenen Buchstaben (ټ ډ ړ ږ ښ ګ ڼ ې ۍ ځ څ): Nachricht ist vermutlich nicht Paschtu.")
    if lang in ("fa", "prs") and chars & PASHTO_LETTERS:
        probs.append("Paschtu-Buchstaben in einer persischen Nachricht.")
    if lang in ("fa", "prs", "ar"):   # Pashto spells some vowels with Arabic yeh, so it is not checked here
        ar = sum(body.count(c) for c in ARABIC_FORMS)
        fa = sum(body.count(c) for c in PERSIAN_FORMS)
        if lang == "ar" and ar + fa and ar < 0.8 * (ar + fa):
            probs.append("Persische Buchstabenformen (ی، ک) statt arabischer (ي، ك) in einer arabischen Nachricht.")
        if lang != "ar" and ar + fa and fa < 0.8 * (ar + fa):
            probs.append("Arabische Buchstabenformen (ي، ك) statt persischer (ی، ک).")
    if lang == "en" and chars & DE_LETTERS:
        probs.append("Deutsche Buchstaben (ä, ö, ü, ß) außerhalb der Namen und Anschrift in einer englischen Nachricht.")
    return probs


# ----------------------------------------------------------------------------------------------
# Finding values

def _norm_token(tok: str, script: str) -> str:
    return norm_arabic(tok) if script == "arabic" else fold(tok)


def _windows_with(text: str, year: int, radius: int = 6) -> list[list[str]]:
    toks = tokens(text)
    out = []
    for i, t in enumerate(toks):
        if t.isdigit() and int(t) == year:
            out.append(toks[max(0, i - radius): i + radius + 1])
    return out


def _numeric_date(text: str, d: int, m: int, y: int) -> bool:
    t = to_western_digits(text)
    pats = [rf"(?<!\d)0?{d}\s?[./-]\s?0?{m}\s?[./-]\s?{y}(?!\d)", rf"(?<!\d){y}\s?[./-]\s?0?{m}\s?[./-]\s?0?{d}(?!\d)"]
    return any(re.search(p, t) for p in pats)


def gregorian_date_found(text: str, lang: str, script: str, date_str: str) -> bool:
    dte = parse_date(date_str)
    if _numeric_date(text, dte.day, dte.month, dte.year):
        return True
    names = [_norm_token(n, script) for n in pools.GREGORIAN_MONTHS[lang][dte.month - 1]]
    for win in _windows_with(text, dte.year):
        if not any(t.isdigit() and int(t) == dte.day for t in win):
            continue
        normed = [_norm_token(t, script) for t in win if not t.isdigit()]
        joined = " ".join(normed)
        if any((" " in n and n in joined) or n in normed for n in names):
            return True
    return False


def _fuzzy_month(token: str, variants: list[str]) -> bool:
    t = latinize(token)
    if not t.isalpha():
        return False
    for v in variants:
        if len(v) <= 4 or len(t) <= 4:
            if t == v:
                return True
        elif SequenceMatcher(None, t, v).ratio() >= 0.8:
            return True
    return False


def solar_date_found(text: str, script: str, origin: str, sb: dict) -> bool:
    """Day, solar month name and solar year close together (any spelling of the household's month names)."""
    systems = ["iranian"] if origin == "IR" else ["afghan", "pashto"]
    native = set()
    for s in systems:
        names = pools.SOLAR_MONTHS[s]
        native.add(norm_arabic(names["native"][sb["month"] - 1]))
        if "arabic" in names:
            ar = norm_arabic(names["arabic"][sb["month"] - 1])
            native |= {ar, ar[2:] if ar.startswith("ال") else ar}
    variants = [v for s in systems for v in pools.SOLAR_VARIANTS[s][sb["month"] - 1]]
    for win in _windows_with(text, sb["year"]):
        if not any(t.isdigit() and int(t) == sb["day"] for t in win):
            continue
        for t in win:
            if t.isdigit():
                continue
            na = norm_arabic(t)
            if na in native or (na.startswith("ال") and na[2:] in native) or (na.startswith("و") and na[1:] in native):
                return True
            if _fuzzy_month(t, variants):
                return True
    return False


def _count_found(text: str, value: int, german: bool) -> bool:
    if value in numbers(text):
        return True
    if german:
        words = [pools.GERMAN_NUMBER_WORDS.get(fold(t)) for t in tokens(text)]
        if value in words:
            return True
        if value == 0 and re.search(r"kinderlos|keine kinder|keine eigenen kinder", fold(text)):
            return True
    return False


def _plz_found(text: str, plz: str) -> bool:
    return re.search(rf"(?<!\d){plz}(?!\d)", to_western_digits(text)) is not None


def _self_correction_ok(text: str, wrong: int, true: int, max_gap: int = 80) -> bool:
    spans = numbers_with_spans(text)
    w = [s for v, s, _ in spans if v == wrong]
    t = [s for v, s, _ in spans if v == true]
    return any(0 < tj - wi <= max_gap for wi in w for tj in t)


CORRECTION_MARKERS = re.compile(r"\b(nein|ne|nee|moment|entschuldigung|verzeihung|pardon|sorry|korrektur|ich meine|"
                                r"äh|ach|stopp|halt|warte|quatsch|falsch|sondern|genauer gesagt)\b", re.I)


def correction_is_clear(german: str, wrong: int, true: int, max_gap: int = 80) -> bool:
    """In German text (message or back-translation): the first value, a correction word, then the true value,
    with no "nicht"/"statt" in between ("2303, nicht 2103" reads the other way round)."""
    t = to_western_digits(german)
    spans = numbers_with_spans(t)
    for v1, _, e1 in spans:
        if v1 != wrong:
            continue
        for v2, s2, _ in spans:
            if v2 == true and 0 < s2 - e1 <= max_gap:
                between = t[e1:s2]
                if CORRECTION_MARKERS.search(between) and not re.search(r"\b(nicht|statt|anstatt)\b", between, re.I):
                    return True
    return False


# ----------------------------------------------------------------------------------------------

def check_message(cfg: dict, h: dict, lang: str, text: str, back_de: str | None) -> CheckResult:
    r = CheckResult()
    text = (text or "").strip()
    if not text:
        r.fail("Leere Nachricht.")
        return r
    ref = cfg["reference_language"]
    script = cfg["languages"][lang]["script"]
    e, d = h["expected"], h["details"]

    # 0. One paragraph, plausible length, no remarks by the generator
    if re.search(r"\n\s*\n", text):
        r.fail("Mehr als ein Absatz: genau eine Nachricht in einem Absatz.")
    if len(text) > int(cfg["checks"]["max_chars"]):
        r.fail(f"Zu lang ({len(text)} Zeichen): 2 bis 5 Sätze.")
    if META_RE.search(text):
        r.fail("Anmerkung oder Korrekturhinweis im Text: nur die Nachricht selbst.")
    german_back = text if lang == ref else (back_de or "")
    origin = h["origin"]

    # 1. Script and language letters
    share, body = script_share(text, script, latin_literals(h))
    r.script_share = share
    if share < float(cfg["checks"]["script_min_share"]):
        r.fail(f"Schrift: nur {share:.0%} der Buchstaben in der erwarteten Schrift ({script}).")
    for p in _language_letters(lang, body):
        r.fail(p)

    # 2. Digits
    from .prompts import digit_rule
    expected_digits, _ = digit_rule(cfg, h, lang)
    systems = digit_systems(text)
    if systems - {expected_digits}:
        names = {"western": "westliche", "arabic_indic": "ostarabische", "persian": "persische"}
        r.fail(f"Ziffernsystem: nur {names[expected_digits]} Ziffern verwenden "
               f"(gefunden: {', '.join(names[s] for s in sorted(systems))}).")

    # 3. German terms
    if lang != ref:
        required = set(d["german_terms"])
        for term in pools.GERMAN_TERMS_ALL:
            present = contains_latin(text, term, trailing_boundary=False)
            if term in required and not present:
                r.fail(f"Das deutsche Wort „{term}“ fehlt (unübersetzt, lateinisch).")
            if term not in required and present:
                r.fail(f"Das deutsche Wort „{term}“ darf nicht vorkommen.")

    # 4. Expected values
    def found(fieldname: str, direct: bool, via_back: bool, what: str) -> None:
        if direct:
            r.found[fieldname] = "direkt"
        elif via_back:
            r.found[fieldname] = "Rückübersetzung"
        else:
            r.fail(f"{what} nicht gefunden.")

    for part in ("vorname", "familienname"):
        passport = e[part]
        label = "Vorname" if part == "vorname" else "Familienname"
        found(part, contains_latin(text, passport), False, f"{label} in Passschreibweise „{passport}“ (lateinisch)")
        usual = d["name_usual"].get(part)
        if usual and not contains_latin(text, usual):
            r.fail(f"Die übliche Schreibweise „{usual}“ fehlt; nenne beide Schreibweisen.")

    sb = d["solar_birth"]
    if sb:
        found("geburtsdatum", solar_date_found(text, script, origin, sb), solar_date_found(german_back, "latin", origin, sb),
              f"Geburtsdatum im Sonnenkalender ({sb['day']} {solar.month_names(origin, lang, sb['month'])['latin']} {sb['year']})")
        gyear = parse_date(e["geburtsdatum"]).year
        if gyear in numbers(text):
            r.fail("Das gregorianische Geburtsjahr darf nicht vorkommen (nur Sonnenkalender).")
    else:
        found("geburtsdatum", gregorian_date_found(text, lang, script, e["geburtsdatum"]),
              gregorian_date_found(german_back, "de", "latin", e["geburtsdatum"]), "Geburtsdatum")

    nat_hit = re.search(NATIONALITY_RE[e["staatsangehoerigkeit"]], fold(german_back)) is not None
    found("staatsangehoerigkeit", lang == ref and nat_hit, nat_hit,
          f"Staatsangehörigkeit ({e['staatsangehoerigkeit']}) ausdrücklich")

    for f, label in (("personen_im_haushalt", "Zahl der Personen"), ("kinder_unter_18", "Zahl der Kinder")):
        found(f, _count_found(text, e[f], lang == ref), _count_found(german_back, e[f], True), label)
    found("nettoeinkommen", e["nettoeinkommen"] in numbers(text), e["nettoeinkommen"] in numbers(german_back),
          "Nettoeinkommen")

    if e["arbeitgeber"]:
        core = employer_core(e["arbeitgeber"])
        found("arbeitgeber", contains_latin(text, core), contains_latin(german_back, core),
              f"Arbeitgeber „{e['arbeitgeber']}“")
    if e["beschaeftigt_seit"]:
        found("beschaeftigt_seit", gregorian_date_found(text, lang, script, e["beschaeftigt_seit"]),
              gregorian_date_found(german_back, "de", "latin", e["beschaeftigt_seit"]), "Beschäftigungsbeginn")
    hn = int(re.sub(r"\D", "", d["house_number"]))
    found("strasse_hausnummer", contains_latin(text, d["street"]) and hn in numbers(text),
          contains_latin(german_back, d["street"]) and hn in numbers(german_back), "Straße und Hausnummer")
    if e["plz"]:
        found("plz", _plz_found(text, e["plz"]), _plz_found(german_back, e["plz"]), "Postleitzahl")
    found("ort", contains_latin(text, e["ort"]), contains_latin(german_back, e["ort"]), f"Ort „{e['ort']}“")

    # 5. Omitted field really missing; no foreign numbers
    omit, omitted_value = h["omitted"], h["omitted_value"]
    both = [text, german_back]
    if omit == "arbeitgeber":
        core = employer_core(omitted_value)
        if any(contains_latin(t, core) for t in both) or any(LEGAL_FORM_RE.search(t) for t in both):
            r.fail("Der Arbeitgeber darf nicht genannt werden (auch kein anderer Firmenname).")
    elif omit == "beschaeftigt_seit":
        if any(parse_date(omitted_value).year in numbers(t) for t in both):
            r.fail("Der Beginn der Beschäftigung (Jahr) darf nicht vorkommen.")
    elif omit == "plz":
        if any(re.search(r"(?<!\d)\d{5}(?!\d)", to_western_digits(t)) for t in both):
            r.fail("Die Postleitzahl darf nicht vorkommen.")

    values = dict(e)
    values[omit] = omitted_value
    allowed = message_numbers(values, omit, d)
    sc = d["self_correction"]
    if sc:
        allowed.add(sc["wrong"])
    extra = sorted({n for n in numbers(text)} - allowed)
    if extra:
        r.fail(f"Zusätzliche Zahl(en) {', '.join(map(str, extra))}: nenne keine weiteren Zahlen.")

    # 6. Self-correction: present in the message and unambiguous in German
    if sc:
        if not _self_correction_ok(text, sc["wrong"], sc["true"]):
            r.fail(f"Selbstkorrektur fehlt: erst {sc['wrong']}, dann sofort die Korrektur auf {sc['true']}.")
        elif not correction_is_clear(german_back, sc["wrong"], sc["true"]):
            r.fail(f"Selbstkorrektur ist nicht eindeutig: es muss klar sein, dass {sc['true']} gilt und {sc['wrong']} "
                   f"ein Versprecher war (etwa „{sc['wrong']}, nein, {sc['true']}“).")
    return r
