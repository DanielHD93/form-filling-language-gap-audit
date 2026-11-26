from formaudit.textnorm import contains_latin, digit_systems, fold, numbers, to_western_digits


def test_eastern_digits_to_western():
    assert to_western_digits("٠١٢٣٤٥٦٧٨٩") == "0123456789"
    assert to_western_digits("۰۱۲۳۴۵۶۷۸۹") == "0123456789"
    assert to_western_digits("Kastanienallee ۱۳۴a") == "Kastanienallee 134a"


def test_digit_systems():
    assert digit_systems("٢٤ يوليو ١٩٨٧") == {"arabic_indic"}
    assert digit_systems("۲۴ جولای ۱۹۸۷") == {"persian"}
    assert digit_systems("Sonnenstraße ۳۷, 48143") == {"persian", "western"}
    assert digit_systems("keine Ziffern") == set()


def test_numbers_with_separators():
    assert numbers("١٬٤٦٦ يورو") == [1466]               # Arabic thousands separator
    assert numbers("۲۳۰۳، نه، ۲۱۰۳ یورو") == [2303, 2103]  # Arabic comma between numbers
    assert numbers("1.466,00 € netto") == [1466]
    assert numbers("€1,466.00") == [1466]
    assert numbers("1 466 евро") == [1466]
    assert numbers("am 3.05.1988") == [3, 5, 1988]
    assert numbers("PLZ 04109, Nr. 134a") == [4109, 134]


def test_case_folding_keeps_letters_apart():
    assert fold("YILMAZ") == fold("Yılmaz")
    assert fold("AYŞE") == fold("Ayşe")
    assert fold("Ayse") != fold("AYŞE")
    assert fold("MAHMUD") != fold("Mahmoud")


def test_latin_literal_boundaries():
    assert contains_latin("اسمي SARAH Weber", "Sarah")
    assert not contains_latin("Ich heiße Sarah", "Sara")
    assert contains_latin("Jobcenter'dan mektup geldi", "Jobcenter", trailing_boundary=False)
