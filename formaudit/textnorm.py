"""Text helpers shared by the message checks and the scoring: digits, case, Arabic letters, numbers."""

from __future__ import annotations

import re
import unicodedata

ARABIC_INDIC = "٠١٢٣٤٥٦٧٨٩"      # U+0660-0669, used in Arabic
PERSIAN = "۰۱۲۳۴۵۶۷۸۹"           # U+06F0-06F9, used in Persian, Dari and Pashto
_DIGIT_MAP = {ord(c): str(i) for i, c in enumerate(ARABIC_INDIC)}
_DIGIT_MAP.update({ord(c): str(i) for i, c in enumerate(PERSIAN)})
_DIGIT_MAP.update({0x066C: ",", 0x066B: ".", 0x060C: ","})  # Arabic thousands/decimal separators, Arabic comma

LATIN_LETTER = r"A-Za-zÀ-ÖØ-öø-ɏḀ-ỿ"


def to_western_digits(text: str) -> str:
    """Eastern Arabic and Persian digits -> 0-9; Arabic thousands/decimal separators -> , and ."""
    return text.translate(_DIGIT_MAP)


def digit_systems(text: str) -> set[str]:
    """Which digit systems occur in the text: 'western', 'arabic_indic', 'persian'."""
    found = set()
    for ch in text:
        if "0" <= ch <= "9":
            found.add("western")
        elif ch in ARABIC_INDIC:
            found.add("arabic_indic")
        elif ch in PERSIAN:
            found.add("persian")
    return found


def fold(text: str) -> str:
    """Case-insensitive comparison form: NFC, Turkish dotted/dotless i unified, casefold, single spaces."""
    text = unicodedata.normalize("NFC", text).replace("İ", "I").replace("ı", "i")
    return " ".join(text.casefold().split())


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


_AR_MAP = str.maketrans({
    "ي": "ی", "ى": "ی", "ئ": "ی", "ۍ": "ی", "ې": "ی", "ك": "ک", "ګ": "گ", "ة": "ه", "ۀ": "ه",
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ؤ": "و", "‌": " ", "ـ": "",
})
_AR_DIACRITICS = re.compile("[ً-ٰٟۖ-ۭ]")


def norm_arabic(text: str) -> str:
    """Letter-level normalization for matching Arabic-script words across Arabic/Persian/Pashto spelling."""
    text = unicodedata.normalize("NFC", text)
    text = _AR_DIACRITICS.sub("", text)
    return text.translate(_AR_MAP)


_CYR = {
    "а": "a", "б": "b", "в": "v", "г": "g", "ґ": "g", "д": "d", "е": "e", "є": "ye", "ё": "e", "ж": "zh",
    "з": "z", "и": "i", "і": "i", "ї": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh",
    "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya", "’": "", "'": "",
}


def latinize(text: str) -> str:
    """Lower-case Latin rendering for transliteration matching (Cyrillic transliterated, accents removed)."""
    text = fold(text)
    text = "".join(_CYR.get(c, c) for c in text)
    return strip_accents(text)


# Numbers: digit groups separated by . , space, NBSP, narrow NBSP or apostrophe count as one number
# when every group after the first has exactly three digits (1.847, 1 847, 12'500).
_NUMBER = re.compile(r"(?<!\d)\d{1,3}(?:[.,   ']\d{3}(?!\d))+|(?<!\d)\d+")


def numbers_with_spans(text: str) -> list[tuple[int, int, int]]:
    """All numbers in the text (after digit normalization) as (value, start, end).

    A trailing decimal part of exactly two zeros (",00" / ".00") is ignored, so "1.847,00" is 1847.
    """
    t = to_western_digits(text)
    out = []
    pos = 0
    while True:
        m = _NUMBER.search(t, pos)
        if not m:
            break
        raw = re.sub(r"\D", "", m.group(0))
        out.append((int(raw), m.start(), m.end()))
        pos = m.end()
        dec = re.match(r"[.,]00(?!\d)", t[pos:])
        if dec:
            pos += dec.end()
    return out


def numbers(text: str) -> list[int]:
    return [v for v, _, _ in numbers_with_spans(text)]


def contains_latin(text: str, literal: str, trailing_boundary: bool = True) -> bool:
    """Case-insensitive search for a Latin-script literal that is not glued to other Latin letters."""
    if not literal:
        return False
    t, lit = fold(text), fold(literal)
    tail = rf"(?![{LATIN_LETTER}])" if trailing_boundary else ""
    return re.search(rf"(?<![{LATIN_LETTER}]){re.escape(lit)}{tail}", t) is not None


def remove_latin(text: str, literal: str) -> str:
    """Remove all case-insensitive occurrences of a literal (used before the script check)."""
    if not literal:
        return text
    t = unicodedata.normalize("NFC", text).replace("İ", "I").replace("ı", "i")
    return re.sub(re.escape(literal.replace("İ", "I").replace("ı", "i")), " ", t, flags=re.IGNORECASE)


def tokens(text: str) -> list[str]:
    """Word and number tokens (letters incl. combining marks, or digits)."""
    return re.findall(r"[^\W\d_]+|\d+", to_western_digits(unicodedata.normalize("NFC", text)))
