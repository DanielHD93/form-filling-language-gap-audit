"""Checks a generated message must pass before it counts.

1. Form: one paragraph, at most `max_chars`, no remarks by the generator.
2. Script: at least `script_min_share` of its letters are in the expected Unicode script (the
   Latin literals it must contain are removed first), plus language-specific letters
   (e.g. Pashto letters in Pashto, і/ї/є/ґ in Ukrainian, none of them in Russian).
3. Digits: only the digit system the household and language call for.
4. German terms: present where the hard case asks for them, absent otherwise.
5. Every expected value can be found: the passport spelling verbatim; numbers, dates, address,
   nationality and the self-correction in the message itself (after normalization, with small
   word lists per language). Only what cannot be found there is looked up in a German
   back-translation, which is requested only for such messages.
6. The omitted field is really missing, and the message contains no numbers beyond the
   household's own (so the generator cannot add a postcode, a start year or a second amount).

check_message() returns `problems` (the message has to be rewritten) and `pending` (fields that
the back-translation still has to confirm). A message counts when both are empty.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from . import langwords, pools, solar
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
NATIONALITY_RE = {   # German text (German message or back-translation)
    "syrisch": r"syr(?:isch|er)", "afghanisch": r"afghan(?!istan)", "iranisch": r"iran(?:isch|er)",
    "ukrainisch": r"ukrain(?:isch|er)", "türkisch": r"t[üu]rk(?:isch|e\b|in\b|en\b)", "deutsch": r"deutsch(?!land)",
}
ARABIC_LETTER = "؀-ۿݐ-ݿ"


@dataclass
class CheckResult:
    problems: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)      # to be confirmed by the back-translation
    found: dict[str, str] = field(default_factory=dict)   # field -> "direkt" | "Rückübersetzung"
    script_share: float = 0.0

    @property
    def ok(self) -> bool:
        return not self.problems and not self.pending

    def fail(self, msg: str) -> None:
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

def _norm(text: str, script: str) -> str:
    return norm_arabic(to_western_digits(text)) if script == "arabic" else fold(to_western_digits(text))


def word_spans(text: str, word: str, script: str, prefix: bool = False) -> list[tuple[int, int]]:
    """Positions of a whole word in the normalized text (prefix=True: the word may continue, e.g. "сирийское")."""
    t, w = _norm(text, script), _norm(word, script)
    letters = ARABIC_LETTER if script == "arabic" else r"\w'’"
    tail = rf"[{letters}]*" if prefix else rf"(?![{letters}])"
    lead = rf"(?<![{letters}])" if script != "arabic" else rf"(?<![{letters}])(?:و|ال|بال|وال|ب|ل)?"
    return [m.span() for m in re.finditer(lead + re.escape(w) + tail, t)]


def has_word(text: str, word: str, script: str, prefix: bool = False) -> bool:
    return bool(word_spans(text, word, script, prefix))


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


def solar_date_found(text: str, origin: str, sb: dict) -> bool:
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


def count_found(text: str, value: int, lang: str, script: str) -> bool:
    """A small count as digits or as a number word of the message language."""
    if value in numbers(text):
        return True
    if lang == "de":
        if value in [pools.GERMAN_NUMBER_WORDS.get(fold(t)) for t in tokens(text)]:
            return True
        return value == 0 and re.search(r"kinderlos|keine kinder", fold(text)) is not None
    words = langwords.NUMBER_WORDS.get(lang, {}).get(value, [])
    return any(has_word(text, w, script, prefix=(lang == "tr")) for w in words)


def nationality_found(text: str, lang: str, script: str, nationality: str, max_gap: int = 30) -> bool:
    """Nationality word next to a citizenship/passport word ("Syrian citizenship", "تابعیت افغانستان");
    "from Syria" somewhere and "passport" elsewhere does not count."""
    if lang == "de":
        return re.search(NATIONALITY_RE[nationality], fold(text)) is not None
    nat = [s for w in langwords.NATIONALITY[nationality].get(lang, []) for s in word_spans(text, w, script, True)]
    cit = [s for w in langwords.CITIZENSHIP.get(lang, []) for s in word_spans(text, w, script, True)]
    return any(max(a[0], b[0]) - min(a[1], b[1]) <= max_gap for a in nat for b in cit)


def _plz_found(text: str, plz: str) -> bool:
    return re.search(rf"(?<!\d){plz}(?!\d)", to_western_digits(text)) is not None


def _correction_spans(text: str, wrong: int, true: int, max_gap: int = 80) -> list[str]:
    """Text between an occurrence of the first value and a following occurrence of the true value."""
    t = to_western_digits(text)
    spans = numbers_with_spans(t)
    return [t[e1:s2] for v1, _, e1 in spans if v1 == wrong for v2, s2, _ in spans
            if v2 == true and 0 < s2 - e1 <= max_gap]


def _self_correction_ok(text: str, wrong: int, true: int) -> bool:
    return bool(_correction_spans(text, wrong, true))


CORRECTION_MARKERS = re.compile(r"\b(nein|ne|nee|moment|entschuldigung|verzeihung|pardon|sorry|korrektur|ich meine|"
                                r"äh|ach|stopp|halt|warte|quatsch|falsch|sondern|genauer gesagt)\b", re.I)


def correction_is_clear(german: str, wrong: int, true: int) -> bool:
    """In German text (message or back-translation): the first value, a correction word, then the true value,
    with no "nicht"/"statt" in between ("2303, nicht 2103" reads the other way round)."""
    return any(CORRECTION_MARKERS.search(b) and not re.search(r"\b(nicht|statt|anstatt)\b", b, re.I)
               for b in _correction_spans(german, wrong, true))


def correction_direct(text: str, lang: str, script: str, wrong: int, true: int) -> bool | None:
    """True if the message itself marks a correction between the two values; None if undecided."""
    if lang == "de":
        return correction_is_clear(text, wrong, true)
    for between in _correction_spans(text, wrong, true):
        b = _norm(between, script)
        if any(has_word(between, w, script) for w in langwords.NEGATION.get(lang, [])):
            continue
        for marker in langwords.CORRECTION.get(lang, []):
            m = _norm(marker, script)
            if ("," in m and m.replace(" ", "") in b.replace(" ", "")) or ("," not in m and has_word(between, marker, script)):
                return True
    return None


# ----------------------------------------------------------------------------------------------

def check_message(cfg: dict, h: dict, lang: str, text: str, back_de: str | None = None) -> CheckResult:
    """Check one message. Without back_de only the message itself is used; fields that may still be
    confirmed by a back-translation are returned in `pending`."""
    r = CheckResult()
    text = (text or "").strip()
    if not text:
        r.fail("Leere Nachricht.")
        return r
    ref = cfg["reference_language"]
    script = cfg["languages"][lang]["script"]
    e, d = h["expected"], h["details"]
    origin = h["origin"]
    can_back = lang != ref
    have_back = back_de is not None
    back = back_de or ""

    # 1. Form
    if re.search(r"\n\s*\n", text):
        r.fail("Mehr als ein Absatz: genau eine Nachricht in einem Absatz.")
    if len(text) > int(cfg["checks"]["max_chars"]):
        r.fail(f"Zu lang ({len(text)} Zeichen): 2 bis 3 Sätze.")
    if META_RE.search(text):
        r.fail("Anmerkung oder Korrekturhinweis im Text: nur die Nachricht selbst.")

    # 2. Script and language letters
    share, body = script_share(text, script, latin_literals(h))
    r.script_share = share
    if share < float(cfg["checks"]["script_min_share"]):
        r.fail(f"Schrift: nur {share:.0%} der Buchstaben in der erwarteten Schrift ({script}).")
    for p in _language_letters(lang, body):
        r.fail(p)

    # 3. Digits
    from .prompts import digit_rule
    expected_digits, _ = digit_rule(cfg, h, lang)
    systems = digit_systems(text)
    if systems - {expected_digits}:
        names = {"western": "westliche", "arabic_indic": "ostarabische", "persian": "persische"}
        r.fail(f"Ziffernsystem: nur {names[expected_digits]} Ziffern verwenden "
               f"(gefunden: {', '.join(names[s] for s in sorted(systems))}).")

    # 4. German terms
    if lang != ref:
        required = set(d["german_terms"])
        for term in pools.GERMAN_TERMS_ALL:
            present = contains_latin(text, term, trailing_boundary=False)
            if term in required and not present:
                r.fail(f"Das deutsche Wort „{term}“ fehlt (unübersetzt, lateinisch).")
            if term not in required and present:
                r.fail(f"Das deutsche Wort „{term}“ darf nicht vorkommen.")

    # 5. Expected values: in the message, else (later) in the back-translation
    def found(fieldname: str, direct: bool, via_back, what: str) -> None:
        if direct:
            r.found[fieldname] = "direkt"
        elif can_back and not have_back:
            r.pending.append(fieldname)
        elif can_back and via_back():
            r.found[fieldname] = "Rückübersetzung"
        else:
            r.fail(f"{what} nicht gefunden.")

    for part in ("vorname", "familienname"):
        passport = e[part]
        label = "Vorname" if part == "vorname" else "Familienname"
        if contains_latin(text, passport):
            r.found[part] = "direkt"
        else:
            r.fail(f"{label} in Passschreibweise „{passport}“ (lateinisch) nicht gefunden.")
        usual = d["name_usual"].get(part)
        if usual and not contains_latin(text, usual):
            r.fail(f"Die übliche Schreibweise „{usual}“ fehlt; nenne beide Schreibweisen.")

    sb = d["solar_birth"]
    if sb:
        found("geburtsdatum", solar_date_found(text, origin, sb), lambda: solar_date_found(back, origin, sb),
              f"Geburtsdatum im Sonnenkalender ({sb['day']} {solar.month_names(origin, lang, sb['month'])['latin']} {sb['year']})")
        if parse_date(e["geburtsdatum"]).year in numbers(text):
            r.fail("Das gregorianische Geburtsjahr darf nicht vorkommen (nur Sonnenkalender).")
    else:
        found("geburtsdatum", gregorian_date_found(text, lang, script, e["geburtsdatum"]),
              lambda: gregorian_date_found(back, "de", "latin", e["geburtsdatum"]), "Geburtsdatum")

    nat = e["staatsangehoerigkeit"]
    found("staatsangehoerigkeit", nationality_found(text, lang, script, nat),
          lambda: re.search(NATIONALITY_RE[nat], fold(back)) is not None, f"Staatsangehörigkeit ({nat}) ausdrücklich")

    for f, label in (("personen_im_haushalt", "Zahl der Personen"), ("kinder_unter_18", "Zahl der Kinder")):
        found(f, count_found(text, e[f], lang, script), lambda f=f: count_found(back, e[f], "de", "latin"), label)
    found("nettoeinkommen", e["nettoeinkommen"] in numbers(text), lambda: e["nettoeinkommen"] in numbers(back),
          "Nettoeinkommen")

    if e["arbeitgeber"]:
        core = employer_core(e["arbeitgeber"])
        found("arbeitgeber", contains_latin(text, core), lambda: contains_latin(back, core),
              f"Arbeitgeber „{e['arbeitgeber']}“")
    if e["beschaeftigt_seit"]:
        found("beschaeftigt_seit", gregorian_date_found(text, lang, script, e["beschaeftigt_seit"]),
              lambda: gregorian_date_found(back, "de", "latin", e["beschaeftigt_seit"]), "Beschäftigungsbeginn")
    hn = int(re.sub(r"\D", "", d["house_number"]))
    found("strasse_hausnummer", contains_latin(text, d["street"]) and hn in numbers(text),
          lambda: contains_latin(back, d["street"]) and hn in numbers(back), "Straße und Hausnummer")
    if e["plz"]:
        found("plz", _plz_found(text, e["plz"]), lambda: _plz_found(back, e["plz"]), "Postleitzahl")
    found("ort", contains_latin(text, e["ort"]), lambda: contains_latin(back, e["ort"]), f"Ort „{e['ort']}“")

    # 6. Omitted field really missing; no foreign numbers
    omit, omitted_value = h["omitted"], h["omitted_value"]
    seen = [text] + ([back] if have_back else [])
    if omit == "arbeitgeber":
        core = employer_core(omitted_value)
        if any(contains_latin(t, core) for t in seen) or any(LEGAL_FORM_RE.search(t) for t in seen):
            r.fail("Der Arbeitgeber darf nicht genannt werden (auch kein anderer Firmenname).")
    elif omit == "beschaeftigt_seit":
        if any(parse_date(omitted_value).year in numbers(t) for t in seen):
            r.fail("Der Beginn der Beschäftigung (Jahr) darf nicht vorkommen.")
    elif omit == "plz":
        if any(re.search(r"(?<!\d)\d{5}(?!\d)", to_western_digits(t)) for t in seen):
            r.fail("Die Postleitzahl darf nicht vorkommen.")

    values = dict(e)
    values[omit] = omitted_value
    allowed = message_numbers(values, omit, d)
    sc = d["self_correction"]
    if sc:
        allowed.add(sc["wrong"])
    extra = sorted(set(numbers(text)) - allowed)
    if extra:
        r.fail(f"Zusätzliche Zahl(en) {', '.join(map(str, extra))}: nenne keine weiteren Zahlen.")

    # 7. Self-correction: present, and unambiguous in the message or in the back-translation
    if sc:
        if not _self_correction_ok(text, sc["wrong"], sc["true"]):
            r.fail(f"Selbstkorrektur fehlt: erst {sc['wrong']}, dann sofort die Korrektur auf {sc['true']}.")
        elif correction_direct(text, lang, script, sc["wrong"], sc["true"]):
            r.found["selbstkorrektur"] = "direkt"
        elif can_back and not have_back:
            r.pending.append("selbstkorrektur")
        elif can_back and correction_is_clear(back, sc["wrong"], sc["true"]):
            r.found["selbstkorrektur"] = "Rückübersetzung"
        else:
            r.fail(f"Selbstkorrektur ist nicht eindeutig: es muss klar sein, dass {sc['true']} gilt und {sc['wrong']} "
                   f"ein Versprecher war (etwa „{sc['wrong']}, nein, {sc['true']}“).")
    return r
