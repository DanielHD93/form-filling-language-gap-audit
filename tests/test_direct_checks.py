import copy

import pytest

from formaudit import checks, prompts
from formaudit.households import make_households
from formaudit.llm import LLM


def test_parse_messages_takes_last_block_per_language():
    raw = ('<nachricht sprache="de">Hallo</nachricht>\n<nachricht sprache="ar">مرحبا</nachricht>\n'
           '<nachricht sprache="de">Hallo, zweite Fassung</nachricht>')
    assert prompts.parse_messages(raw) == {"de": "Hallo, zweite Fassung", "ar": "مرحبا"}
    assert prompts.parse_messages("ohne Markierung") == {}


@pytest.mark.parametrize("text, lang, script, nat", [
    ("وأنا أحمل الجنسية الأفغانية", "ar", "arabic", "afghanisch"),
    ("تابعیت افغانستان دارم", "fa", "arabic", "afghanisch"),
    ("у меня сирийское гражданство", "ru", "cyrillic", "syrisch"),
    ("маю сирійське громадянство", "uk", "cyrillic", "syrisch"),
    ("Suriye vatandaşıyım, Suriye pasaportum var", "tr", "latin", "syrisch"),
    ("I have Syrian citizenship", "en", "latin", "syrisch"),
    ("Ich habe die syrische Staatsangehörigkeit", "de", "latin", "syrisch"),
])
def test_nationality_found(text, lang, script, nat):
    assert checks.nationality_found(text, lang, script, nat)


def test_nationality_needs_a_citizenship_word():
    assert not checks.nationality_found("I come from Syria", "en", "latin", "syrisch")
    assert not checks.nationality_found("у меня сирийское гражданство", "ru", "cyrillic", "iranisch")


@pytest.mark.parametrize("text, lang, script, value", [
    ("منهم طفلان دون سن الثامنة عشرة", "ar", "arabic", 2),
    ("ما سه نفر در خانه هستیم", "fa", "arabic", 3),
    ("я воспитываю двоих детей", "ru", "cyrillic", 2),
    ("я виховую двох дітей сама", "uk", "cyrillic", 2),
    ("evde üç kişiyiz", "tr", "latin", 3),
    ("wir sind zu fünft", "de", "latin", 5),
    ("۲ طفل زیر ۱۸ سال", "prs", "arabic", 2),
])
def test_count_found_with_words_or_digits(text, lang, script, value):
    assert checks.count_found(text, value, lang, script)


@pytest.mark.parametrize("text, lang, script, expected", [
    ("درآمدم ۲۳۰۳، نه، ۲۱۰۳ یورو است", "fa", "arabic", True),
    ("درآمدم ۲۳۰۳، نه، اشتباه گفتم، ۲۱۰۳ یورو است", "fa", "arabic", True),
    ("درآمدم ۲۳۰۳، نه ۲۱۰۳ یورو است", "fa", "arabic", None),      # reads as "2303, not 2103"
    ("دخلي ٢٣٠٣ يورو، لا لحظة، ٢١٠٣ يورو", "ar", "arabic", True),
    ("доход 2303, нет, 2103 евро", "ru", "cyrillic", True),
    ("доход 2303, не 2103 евро", "ru", "cyrillic", None),
    ("maaşım 2303, yok pardon, 2103 Euro", "tr", "latin", True),
    ("2303, nein, 2103 Euro", "de", "latin", True),
    ("2303, nicht 2103 Euro", "de", "latin", False),
])
def test_correction_direct(text, lang, script, expected):
    assert checks.correction_direct(text, lang, script, 2303, 2103) is expected


def test_back_translation_only_for_what_the_message_leaves_open(cfg):
    h = {x["id"]: x for x in make_households(cfg)}["SY-4"]
    text = ("Hi, my name is Mahmud Najjar, I usually write Mahmoud but my passport says MAHMUD. I was born on "
            "24 July 1987 and I come from Syria. We are 4 people with 2 children under 18, my Nettoeinkommen is 1466 "
            "euros on my Lohnabrechnung from Kantine Mittagstisch Sommer GmbH; address Sonnenstraße 37, 48143 Münster.")
    r = checks.check_message(cfg, h, "en", text, None)
    assert not r.problems and r.pending == ["staatsangehoerigkeit"] and not r.ok
    r = checks.check_message(cfg, h, "en", text, "Ich komme aus Syrien und habe die syrische Staatsangehörigkeit.")
    assert r.ok and r.found["staatsangehoerigkeit"] == "Rückübersetzung"
    r = checks.check_message(cfg, h, "en", text, "Ich komme aus Syrien.")
    assert not r.ok and any("Staatsangehörigkeit" in p for p in r.problems)


def test_batch_worst_case_is_half_price(cfg, tmp_path):
    c = copy.deepcopy(cfg)
    c["api"]["cache_dir"] = str(tmp_path)
    llm = LLM(c, offline=True)
    req = {"model": "claude-haiku-5-5", "max_tokens": 3000, "messages": [{"role": "user", "content": "x" * 400}]}
    assert llm._worst_case(req, batch=True) == pytest.approx(llm._worst_case(req) / 2)
