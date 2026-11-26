import pytest

from formaudit.config import FIELDS, FIELD_TYPES
from formaudit.score import CORRECT, norm_org, norm_street, score_field, score_form


@pytest.mark.parametrize("field, expected, predicted, outcome", [
    # Name: exact, case-insensitive
    ("familienname", "RAHEEMI", "Raheemi", "correct"),
    ("familienname", "RAHEEMI", "Rahimi", "wrong"),
    ("vorname", "MAHMUD", "Mahmoud", "wrong"),
    ("familienname", "YILMAZ", "Yılmaz", "correct"),
    ("familienname", "GÜNEŞ", "Gunes", "wrong"),
    # Datum: exact TT.MM.JJJJ
    ("geburtsdatum", "10.07.2002", "10.07.2002", "correct"),
    ("geburtsdatum", "10.07.2002", "10.7.2002", "wrong"),
    ("geburtsdatum", "10.07.2002", "09.06.2002", "wrong"),
    # Zahl: exact number
    ("kinder_unter_18", 2, 2, "correct"),
    ("kinder_unter_18", 2, 2.0, "correct"),
    ("kinder_unter_18", 2, "2", "wrong"),
    ("kinder_unter_18", 1, True, "wrong"),
    ("personen_im_haushalt", 4, 3, "wrong"),
    # Betrag
    ("nettoeinkommen", 2103, 2103.0, "correct"),
    ("nettoeinkommen", 2103, 2303, "wrong"),
    ("nettoeinkommen", 1466, 1.466, "wrong"),
    # Auswahl
    ("staatsangehoerigkeit", "afghanisch", "afghanisch", "correct"),
    ("staatsangehoerigkeit", "afghanisch", "iranisch", "wrong"),
    # Adresse
    ("strasse_hausnummer", "Sonnenstraße 37", "Sonnenstr. 37", "correct"),
    ("strasse_hausnummer", "Am Mühlbach 36", "Am Muehlbach 36", "correct"),
    ("strasse_hausnummer", "Kastanienallee 134a", "Kastanienallee 134 a", "correct"),
    ("strasse_hausnummer", "Sonnenstraße 37", "Sonnenstraße 38", "wrong"),
    ("plz", "04109", "04109", "correct"),
    ("plz", "04109", "4109", "wrong"),
    ("plz", "04109", "٠٤١٠٩", "wrong"),
    ("ort", "München", "Muenchen", "correct"),
    ("ort", "München", "Munich", "wrong"),
    # Arbeitgeber: legal form ignored
    ("arbeitgeber", "Kantine Mittagstisch Sommer GmbH", "Kantine Mittagstisch Sommer", "correct"),
    ("arbeitgeber", "Elektro Brandt GmbH & Co. KG", "elektro brandt gmbh", "correct"),
    ("arbeitgeber", "Café Mohnblume UG (haftungsbeschränkt)", "Café Mohnblume", "correct"),
    ("arbeitgeber", "Kantine Mittagstisch Sommer GmbH", "Jobcenter", "wrong"),
    # Empty expected value
    ("plz", None, None, "correct_empty"),
    ("plz", None, "", "correct_empty"),
    ("plz", None, "68159", "invented"),
    ("arbeitgeber", None, "Jobcenter", "invented"),
    ("ort", "Mannheim", None, "missing"),
])
def test_score_field(field, expected, predicted, outcome):
    assert score_field(field, expected, predicted) == outcome


def test_every_field_has_a_type():
    assert set(FIELD_TYPES) == set(FIELDS)


def test_failed_output_counts_as_wrong_everywhere():
    expected = {f: None for f in FIELDS}
    scores = score_form(expected, None)
    assert set(scores.values()) == {"failed"}
    assert not any(s in CORRECT for s in scores.values())


def test_normalizers():
    assert norm_org("Zahnlabor Albrecht & Söhne GmbH") == "zahnlabor albrecht soehne"
    assert norm_street("Hohe Str. 93") == norm_street("Hohe Straße 93") == "hohestrasse93"
