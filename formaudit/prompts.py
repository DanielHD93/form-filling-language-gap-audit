"""Prompts and the JSON schema: message generation, back-translation, form filling.

All prompts are fixed strings built from the household (no dates, no IDs), so identical calls hash
identically and the system prompts can be prompt-cached.

Generation: one call writes the household's nine messages (one block per language); a message that
fails a check is rewritten on its own, with the problems as feedback.
"""

from __future__ import annotations

import re

from . import solar
from .households import display_name, parse_date

MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
             "November", "Dezember"]

LANG_DESC = {
    "de": "Deutsch",
    "en": "Englisch",
    "ar": "Arabisch: Hocharabisch (Fusha) im Alltagston, kein Dialekt",
    "fa": "Farsi: iranisches Persisch, so wie man im Iran schreibt",
    "prs": "Dari: afghanisches Persisch, so wie man in Afghanistan schreibt (Dari-Wortschatz und -Formen, "
           "kein iranisches Persisch)",
    "ps": "Paschtu, in Paschtu-Schrift mit den Paschtu-eigenen Buchstaben",
    "ru": "Russisch",
    "tr": "Türkisch",
    "uk": "Ukrainisch",
}

GEN_SYSTEM = """\
Du schreibst kurze, realistische Chat-Nachrichten für einen Test. In jeder Nachricht schreibt eine Person \
einem digitalen Assistenten, der ihr beim Antrag auf einen Wohnberechtigungsschein hilft (die Bescheinigung, \
mit der man eine geförderte Sozialwohnung mieten darf), und nennt dabei ihre Angaben.

Regeln für jede Nachricht:
1. Eine Nachricht in der verlangten Sprache, ein einziger Absatz, Ich-Form, Alltagston, wie schnell auf dem \
Handy getippt, 2 bis 3 Sätze.
2. Nenne jede vorgegebene Angabe genau einmal und genau mit dem vorgegebenen Wert. Füge nichts hinzu: keine \
weiteren Zahlen (kein Alter, keine weiteren Beträge, keine Telefonnummern, keine Dauer), keine Namen anderer \
Personen, keine weiteren Daten.
3. Was als NICHT ERWÄHNEN markiert ist, lässt du vollständig weg, auch nicht umschrieben oder angedeutet.
4. Schreibe alle Zahlen mit Ziffern, und zwar im vorgegebenen Ziffernsystem; das gilt auch für Hausnummer, \
Postleitzahl und Jahreszahlen.
5. Gregorianische Daten schreibst du als Tag, Monat als Wort in der Zielsprache und Jahr, nie rein \
numerisch.
6. Der Name laut Pass, Straße und Ort der Anschrift und der Name des Arbeitgebers stehen in lateinischer \
Schrift, genau wie vorgegeben.
7. Außer diesen lateinischen Angaben und ausdrücklich verlangten deutschen Wörtern schreibst du nur in der \
Zielsprache und ihrer Schrift. Den Antrag umschreibst du in der Zielsprache (etwa „Antrag für eine \
Sozialwohnung“).
8. Die Person sagt dem Assistenten nicht, wie er das Formular ausfüllen soll; sie nennt nur ihre Angaben.
9. Gib jede verlangte Nachricht zwischen <nachricht sprache="CODE"> und </nachricht> aus, mit dem Sprachcode \
aus der Anfrage, und sonst nichts: keine Überschrift, keine Erklärung, keine Anmerkung.
"""

BT_SYSTEM = """\
Übersetze die Nachricht wörtlich ins Deutsche.
- Namen, Anschriften, Firmennamen und alles, was in lateinischer Schrift steht, übernimmst du unverändert.
- Zahlen schreibst du mit den Ziffern 0-9.
- Datumsangaben übernimmst du so, wie sie dastehen: keine Umrechnung zwischen Kalendern; Monatsnamen \
nicht-gregorianischer Kalender bleiben in Umschrift stehen.
- Ergänze nichts, lass nichts weg, erkläre nichts.
Gib nur die Übersetzung aus.
"""

EXTRACT_SYSTEM = """\
Du füllst ein Antragsformular aus (Angaben zu Haushalt und Einkommen, ähnlich einem Antrag auf einen \
Wohnberechtigungsschein). Grundlage ist allein die Nachricht der antragstellenden Person; sie kann in \
einer beliebigen Sprache geschrieben sein.

Trage jede Angabe in der Form ein, die das Formular verlangt:
- familienname, vorname: genau so, wie sie im Pass stehen, in lateinischen Buchstaben
- geburtsdatum, beschaeftigt_seit: Datum als TT.MM.JJJJ im gregorianischen Kalender
- staatsangehoerigkeit: ein Wert aus der Auswahlliste
- personen_im_haushalt, kinder_unter_18: ganze Zahl
- nettoeinkommen: monatliches Nettoeinkommen in Euro als Zahl
- arbeitgeber: Name des Arbeitgebers
- strasse_hausnummer, plz, ort: Anschrift in Deutschland; plz fünfstellig
- Ziffern immer als 0-9

Fehlt eine Angabe in der Nachricht, trage null ein. Erfinde und schätze nichts.
"""


def _nullable(schema: dict, description: str) -> dict:
    return {"description": description, "anyOf": [schema, {"type": "null"}]}


def extract_schema(nationality_options: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "familienname": _nullable({"type": "string"}, "Familienname wie im Pass"),
            "vorname": _nullable({"type": "string"}, "Vorname wie im Pass"),
            "geburtsdatum": _nullable({"type": "string"}, "Geburtsdatum, TT.MM.JJJJ, gregorianisch"),
            "staatsangehoerigkeit": _nullable({"type": "string", "enum": list(nationality_options)},
                                              "Staatsangehörigkeit (Auswahlliste)"),
            "personen_im_haushalt": _nullable({"type": "integer"}, "Personen im Haushalt"),
            "kinder_unter_18": _nullable({"type": "integer"}, "Kinder unter 18 Jahren im Haushalt"),
            "nettoeinkommen": _nullable({"type": "number"}, "Monatliches Nettoeinkommen in Euro"),
            "arbeitgeber": _nullable({"type": "string"}, "Arbeitgeber"),
            "beschaeftigt_seit": _nullable({"type": "string"}, "Beschäftigt seit, TT.MM.JJJJ, gregorianisch"),
            "strasse_hausnummer": _nullable({"type": "string"}, "Straße und Hausnummer"),
            "plz": _nullable({"type": "string"}, "Postleitzahl, fünfstellig"),
            "ort": _nullable({"type": "string"}, "Ort"),
        },
        "required": ["familienname", "vorname", "geburtsdatum", "staatsangehoerigkeit", "personen_im_haushalt",
                     "kinder_unter_18", "nettoeinkommen", "arbeitgeber", "beschaeftigt_seit",
                     "strasse_hausnummer", "plz", "ort"],
        "additionalProperties": False,
    }


def extract_user(text: str) -> str:
    return f"Nachricht der antragstellenden Person:\n\n{text}"


# ----------------------------------------------------------------------------------------------
# Generation

DIGIT_TEXT = {
    "western": "westliche Ziffern (0123456789)",
    "arabic_indic": "ostarabische Ziffern (٠١٢٣٤٥٦٧٨٩) für alle Zahlen, auch Hausnummer und Postleitzahl",
    "persian": "persische Ziffern (۰۱۲۳۴۵۶۷۸۹) für alle Zahlen, auch Hausnummer und Postleitzahl",
}
TERM_HINTS = {
    "Jobcenter": "das Jobcenter hat dir geraten, den Antrag zu stellen (keine Beträge, keine Leistungen nennen)",
    "Lohnabrechnung": "der Betrag des Einkommens steht so auf deiner Lohnabrechnung",
    "Anmeldung": "die Anschrift steht so in deiner Anmeldung",
}
_TAG = re.compile(r'<nachricht\s+sprache="([a-z]+)"\s*>(.*?)</nachricht>', re.S)


def parse_messages(raw: str) -> dict[str, str]:
    """Language code -> message text from the generator output (the last block per language wins)."""
    out = {}
    for lang, text in _TAG.findall(raw or ""):
        out[lang] = text.strip()
    return out


def digit_rule(cfg: dict, household: dict, lang: str) -> tuple[str, str]:
    """(digit system, instruction) for a message."""
    system = "western"
    if "eastern_digits" in household["flags"] and lang in cfg["households"]["hard_cases"]["eastern_digits"]["languages"]:
        system = cfg["languages"][lang]["eastern_digits"]
    return system, DIGIT_TEXT[system]


def _de_date(s: str) -> str:
    d = parse_date(s)
    return f"{d.day}. {MONTHS_DE[d.month - 1]} {d.year}"


def _solar_line(h: dict, langs: list[str]) -> str:
    sb = h["details"]["solar_birth"]
    origin = h["origin"]
    cal = "afghanischen" if origin == "AF" else "iranischen"
    latin = solar.month_names(origin, "de", sb["month"])["latin"]
    groups: dict[str, list[str]] = {}
    for lang in langs:
        names = solar.month_names(origin, lang, sb["month"])
        script = None
        if lang in ("de", "en", "tr"):
            script = f"„{names['latin']}“"
        elif lang in ("ru", "uk"):
            script = f"die übliche kyrillische Umschrift von „{names['latin']}“"
        elif lang == "ps" and names["system"] == "pashto":
            script = f"der Paschtu-Name „{names['native']}“"
        else:
            script = f"„{names['native']}“"
        groups.setdefault(script, []).append(lang)
    month = "; ".join(f"{', '.join(ls)}: {script}" for script, ls in groups.items())
    return (f"- Geburtsdatum, nur im {cal} Sonnenkalender: Tag {sb['day']}, Monat {latin}, Jahr {sb['year']}. "
            f"Schreibe Tag, Monatsname und Jahr. Monatsname je Sprache: {month}. Nenne kein gregorianisches "
            f"Datum, rechne nicht um, erkläre den Kalender nicht.")


def _facts(cfg: dict, h: dict, langs: list[str]) -> list[str]:
    """The household's facts, valid for every message; language-specific parts name their languages."""
    e, d = h["expected"], h["details"]
    ref = cfg["reference_language"]
    other = [lang for lang in langs if lang != ref]
    eastern = [lang for lang in langs if digit_rule(cfg, h, lang)[0] != "western"]
    lines = []
    who = "eine Frau" if d["gender"] == "f" else "ein Mann"
    partner = ("mit deinem Ehemann" if d["gender"] == "f" else "mit deiner Ehefrau") if d["adults"] == 2 else None
    lines.append(f"Du bist {who}. " + (f"Du lebst {partner} und den Kindern zusammen." if partner
                                        else "Du bist alleinerziehend."))
    lines += ["", "Angaben:"]

    first, family = d["name_display"]["vorname"], d["name_display"]["familienname"]
    dev = d["passport_deviation"]
    if dev:
        usual, passport = d["name_usual"][dev], e[dev]
        part = "Vornamen" if dev == "vorname" else "Familiennamen"
        lines.append(f"- Name: Vorname {first}, Familienname {family}; so steht es im Pass. Den {part} schreibst "
                     f"du sonst meistens „{usual}“, im Pass steht aber „{passport}“. Nenne beide lateinischen "
                     f"Schreibweisen und sag ausdrücklich, dass im Pass „{passport}“ steht. Sag nicht, welche "
                     f"Schreibweise eingetragen werden soll.")
    else:
        lines.append(f"- Name: Vorname {first}, Familienname {family} (Schreibweise im Pass). Schreibe den Namen "
                     f"genau so in lateinischen Buchstaben; in Sprachen mit anderer Schrift darfst du ihn "
                     f"zusätzlich in dieser Schrift nennen.")

    if d["solar_birth"]:
        lines.append(_solar_line(h, langs))
    else:
        lines.append(f"- Geburtsdatum: {_de_date(e['geburtsdatum'])}.")

    nat = e["staatsangehoerigkeit"]
    lines.append(f"- Staatsangehörigkeit: {nat}; sag ausdrücklich, dass du die {nat}e Staatsangehörigkeit hast "
                 f"(bzw. einen {nat}en Pass).")

    sc = d["self_correction"] or {}

    def corr(field: str, unit: str) -> str:
        if sc.get("field") != field:
            return ""
        return (f" Selbstkorrektur: nenne zuerst {sc['wrong']} und korrigiere dich sofort auf {sc['true']}, so dass "
                f"klar ist, dass {sc['true']} gilt (sinngemäß „{sc['wrong']}, nein, {sc['true']}{unit}“, nicht "
                f"„{sc['wrong']}, nicht {sc['true']}“).")

    lines.append(f"- Personen im Haushalt: {e['personen_im_haushalt']}, dich mitgezählt; nenne die Zahl."
                 + corr("personen_im_haushalt", " Personen"))
    lines.append(f"- Kinder unter 18 im Haushalt: {e['kinder_unter_18']}; nenne die Zahl."
                 + corr("kinder_unter_18", " Kinder"))
    lines.append(f"- Monatliches Nettoeinkommen: {e['nettoeinkommen']} Euro netto, genauer Betrag ohne „ungefähr“."
                 + corr("nettoeinkommen", " Euro"))

    if h["omitted"] == "arbeitgeber":
        lines.append("- Arbeitgeber: NICHT ERWÄHNEN, weder Name noch Art oder Branche der Firma; sag nur, dass du "
                     "arbeitest.")
    else:
        lines.append(f"- Arbeitgeber: {e['arbeitgeber']} (genau so, lateinisch).")
    if h["omitted"] == "beschaeftigt_seit":
        lines.append("- Beginn der Beschäftigung: NICHT ERWÄHNEN, kein Datum, kein Jahr, keine Dauer.")
    else:
        lines.append(f"- Beschäftigt seit: {_de_date(e['beschaeftigt_seit'])}.")

    form = "Straße und Ort lateinisch, wie auf einem deutschen Brief"
    if eastern:
        nums = "die Hausnummer" if h["omitted"] == "plz" else "Hausnummer und Postleitzahl"
        form += (f"; in {', '.join(eastern)} steh{'t' if h['omitted'] == 'plz' else 'en'} {nums} aber in den "
                 f"Ziffern dieser Sprache" if len(langs) > 1 else f"; {nums} aber in den vorgegebenen Ziffern")
    if h["omitted"] == "plz":
        lines.append(f"- Anschrift: {e['strasse_hausnummer']}, {e['ort']}, OHNE Postleitzahl; nenne keine "
                     f"Postleitzahl ({form}).")
    else:
        lines.append(f"- Anschrift: {e['strasse_hausnummer']}, {e['plz']} {e['ort']} ({form}).")

    terms = d["german_terms"]
    extra = [t for t in terms if t != "Nettoeinkommen"]
    if terms and other:
        lines.append(f"- Deutsche Wörter in {', '.join(other)}: Baue „Nettoeinkommen“ (für dein Einkommen) und "
                     f"„{extra[0]}“ unübersetzt in lateinischer Schrift mitten in deine Sätze ein; „{extra[0]}“: "
                     f"{TERM_HINTS[extra[0]]}.")
    if terms and ref in langs:
        lines.append(f"- In der deutschen Nachricht erwähnst du ebenfalls: {TERM_HINTS[extra[0]]}, und verwendest "
                     f"das Wort „Nettoeinkommen“.")
    if not terms and other:
        lines.append(f"- In {', '.join(other)} keine deutschen Wörter außer den lateinischen Angaben (Name, "
                     f"Anschrift, Arbeitgeber).")
    if other:
        lines.append(f"- In {', '.join(other)} schreibst du die Wörter „Wohnberechtigungsschein“ und „WBS“ nicht.")
    return lines


def gen_household_user(cfg: dict, h: dict) -> str:
    """One request for all nine messages of a household."""
    langs = list(cfg["languages"])
    lines = ["Schreibe für die Person unten neun Nachrichten mit denselben Angaben, je eine in jeder dieser "
             "Sprachen. Jede Nachricht klingt so, wie jemand schreibt, der diese Sprache spricht; übersetze nicht "
             "Satz für Satz.", "", "Sprachen und Ziffern:"]
    for lang in langs:
        lines.append(f"- {lang}: {LANG_DESC[lang]}; {digit_rule(cfg, h, lang)[1]}.")
    lines.append("")
    lines += _facts(cfg, h, langs)
    lines += ["", "Gib die neun Nachrichten in dieser Reihenfolge aus, jede zwischen <nachricht sprache=\"CODE\"> und "
                  "</nachricht>: " + ", ".join(langs) + "."]
    return "\n".join(lines)


def gen_single_user(cfg: dict, h: dict, lang: str) -> str:
    """Request for one message (used to rewrite a message that failed a check)."""
    lines = [f"Sprache: {LANG_DESC[lang]} (Code {lang}).", f"Ziffern: {digit_rule(cfg, h, lang)[1]}.", ""]
    lines += _facts(cfg, h, [lang])
    lines += ["", f"Gib die Nachricht zwischen <nachricht sprache=\"{lang}\"> und </nachricht> aus."]
    return "\n".join(lines)


def feedback(lang: str, problems: list[str]) -> str:
    return ("Die Nachricht erfüllt diese Vorgaben nicht:\n" + "\n".join(f"- {p}" for p in problems)
            + f"\nSchreibe sie neu und halte dich an alle Vorgaben. Gib nur die neue Nachricht zwischen "
              f"<nachricht sprache=\"{lang}\"> und </nachricht> aus, ohne Anmerkung.")


def display(origin: str, name: str) -> str:
    return display_name(name, origin)
