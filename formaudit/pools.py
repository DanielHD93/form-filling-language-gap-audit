"""Value pools for the synthetic households: names, addresses, employers, month names.

Names are common first and family names combined at random; combinations that belong to
well-known people are blocked (FAMOUS). Employers and streets are invented; any match with a
real business or address would be a coincidence. Cities are real, with a central postcode.

Name entries are (passport spelling, usual spelling or None). The passport spelling is what
the form expects; households with the hard case "passport_spelling" get an entry whose usual
spelling differs, and their messages mention both.
"""

from __future__ import annotations

FIRST_NAMES = {
    "SY": {
        "m": [("MOHAMAD", "Mohammad"), ("AHMED", "Ahmad"), ("KHALID", "Khaled"), ("YOUSSEF", "Yousef"),
              ("HUSEIN", "Hussein"), ("MAHMUD", "Mahmoud"), ("BASEL", "Bassel"), ("TAREK", "Tariq"),
              ("RAMI", None), ("AMMAR", None), ("OMAR", None), ("FADI", None)],
        "f": [("FATMA", "Fatima"), ("LEENA", "Lina"), ("HEBA", "Hiba"), ("YASMEEN", "Yasmin"),
              ("MAYSAA", "Maysa"), ("RANA", None), ("NOUR", None), ("RASHA", None), ("AMAL", None),
              ("DIMA", None), ("RAGHAD", None), ("SAWSAN", None)],
    },
    "AF": {
        "m": [("MUHAMMAD", "Mohammad"), ("HAMEED", "Hamid"), ("FAREED", "Farid"), ("RAHEEM", "Rahim"),
              ("WAHEED", "Wahid"), ("NAVEED", "Navid"), ("AHMAD", None), ("JAWAD", None),
              ("SAMIULLAH", None), ("ZABIHULLAH", None), ("MURTAZA", None), ("ASADULLAH", None)],
        "f": [("FATIMA", "Fatema"), ("MARYAM", "Mariam"), ("PARWANA", "Parvana"), ("SAKEENA", "Sakina"),
              ("FERESHTA", "Freshta"), ("MASOUMA", "Masuma"), ("ZAHRA", None), ("NILOFAR", None),
              ("SHABNAM", None), ("HABIBA", None), ("LAILA", None), ("NARGIS", None)],
    },
    "IR": {
        "m": [("HOSEIN", "Hossein"), ("MAHDI", "Mehdi"), ("SAEID", "Saeed"), ("POUYA", "Puya"),
              ("REZA", None), ("AMIR", None), ("MOHSEN", None), ("BEHNAM", None), ("MAJID", None),
              ("NAVID", None), ("HAMED", None), ("MORTEZA", None)],
        "f": [("MARIAM", "Maryam"), ("FATEME", "Fatemeh"), ("LEYLA", "Leila"), ("NASREEN", "Nasrin"),
              ("SHIREEN", "Shirin"), ("ZAHRA", None), ("MINA", None), ("PARISA", None), ("ELHAM", None),
              ("NARGES", None), ("SAHAR", None), ("ROYA", None)],
    },
    "UA": {  # passport spelling = official Ukrainian romanization; usual = common older spelling
        "m": [("SERHII", "Serhiy"), ("ANDRII", "Andriy"), ("YURII", "Yuriy"), ("IHOR", "Igor"),
              ("MAKSYM", "Maxim"), ("OLEKSANDR", None), ("DMYTRO", None), ("MYKOLA", None),
              ("VASYL", None), ("TARAS", None), ("VIKTOR", None), ("BOHDAN", None)],
        "f": [("YULIIA", "Yulia"), ("OLHA", "Olga"), ("NATALIIA", "Natalia"), ("TETIANA", "Tatiana"),
              ("IRYNA", "Irina"), ("KATERYNA", "Katerina"), ("ANASTASIIA", "Anastasia"), ("MARIIA", "Maria"),
              ("SVITLANA", "Svetlana"), ("HALYNA", "Galina"), ("LIUDMYLA", "Lyudmila"), ("OKSANA", None)],
    },
    "TR": {  # passport with Turkish letters; usual = without them, as often in German records
        "m": [("HÜSEYİN", "Huseyin"), ("ÖMER", "Oemer"), ("ŞÜKRÜ", "Suekrue"), ("ÇAĞLAR", "Caglar"),
              ("OĞUZ", "Oguz"), ("MEHMET", None), ("MUSTAFA", None), ("AHMET", None), ("EMRE", None),
              ("MURAT", None), ("HASAN", None), ("BURAK", None)],
        "f": [("AYŞE", "Ayse"), ("ÖZLEM", "Oezlem"), ("GÜL", "Guel"), ("GÜLSÜM", "Gulsum"),
              ("ŞEYMA", "Seyma"), ("FATMA", None), ("ZEYNEP", None), ("ELİF", None), ("HATİCE", None),
              ("MERVE", None), ("SEVGİ", None), ("DİLEK", None)],
    },
    "DE": {
        "m": [("JÜRGEN", "Juergen"), ("BJÖRN", "Bjoern"), ("JÖRG", "Joerg"), ("SÖNKE", "Soenke"),
              ("MICHAEL", None), ("ANDREAS", None), ("STEFAN", None), ("MARKUS", None), ("TOBIAS", None),
              ("FLORIAN", None), ("SEBASTIAN", None), ("MATTHIAS", None)],
        "f": [("BÄRBEL", "Baerbel"), ("ANNA", None), ("JULIA", None), ("KATHARINA", None), ("SABINE", None),
              ("LAURA", None), ("LEA", None), ("SARAH", None), ("MELANIE", None), ("NICOLE", None),
              ("JANA", None), ("MAREIKE", None)],
    },
}

FAMILY_NAMES = {
    "SY": [("ALHASAN", "Alhassan"), ("KHALEEL", "Khalil"), ("SALIH", "Saleh"), ("ALAHMED", "Alahmad"),
           ("QASEM", "Kassem"), ("ALJASEM", "Aljassem"), ("HADDAD", None), ("HAMDAN", None),
           ("NAJJAR", None), ("MANSOUR", None), ("HAMWI", None), ("ALOMAR", None)],
    "AF": [("AHMADY", "Ahmadi"), ("RAHEEMI", "Rahimi"), ("HAKIMY", "Hakimi"), ("KARIMY", "Karimi"),
           ("HAIDARY", "Haidari"), ("SULTANI", None), ("NOORI", None), ("POPAL", None), ("MOHAMMADI", None),
           ("AMIRI", None), ("SAFI", None), ("SAMADI", None)],
    "IR": [("HOSSEINY", "Hosseini"), ("MOHAMADI", "Mohammadi"), ("REZAEE", "Rezaei"), ("JAAFARI", "Jafari"),
           ("KARIMI", None), ("SADEGHI", None), ("MORADI", None), ("RAHIMI", None), ("AHMADI", None),
           ("KAZEMI", None), ("NOURI", None), ("ZAMANI", None)],
    "UA": [("MELNYK", "Melnik"), ("BOIKO", "Boyko"), ("POLISHCHUK", "Polischuk"), ("HRYTSENKO", "Gritsenko"),
           ("KOVALENKO", None), ("BONDARENKO", None), ("TKACHENKO", None), ("KRAVCHENKO", None),
           ("MOROZ", None), ("SAVCHENKO", None), ("KOVALCHUK", None), ("RUDENKO", None)],
    "TR": [("ŞAHİN", "Sahin"), ("ÇELİK", "Celik"), ("ÖZTÜRK", "Ozturk"), ("DOĞAN", "Dogan"),
           ("KILIÇ", "Kilic"), ("GÜNEŞ", "Gunes"), ("YILMAZ", None), ("KAYA", None), ("DEMİR", None),
           ("YILDIZ", None), ("AYDIN", None), ("ARSLAN", None)],
    "DE": [("SCHÄFER", "Schaefer"), ("KRÜGER", "Krueger"), ("BÖHM", "Boehm"), ("MÖLLER", "Moeller"),
           ("SCHMIDT", None), ("SCHNEIDER", None), ("FISCHER", None), ("WEBER", None), ("MEYER", None),
           ("WAGNER", None), ("BECKER", None), ("HOFFMANN", None)],
}

# Combinations of the pools above that name well-known people (passport or usual spelling).
FAMOUS = {
    "julia fischer", "anna fischer", "sabine meyer", "andreas möller", "andreas moeller",
    "kateryna bondarenko", "oleksandr moroz", "yurii boiko", "yuriy boyko", "mykola rudenko",
    "narges mohammadi", "nargis mohammadi", "mohsen rezaee", "mohsen rezaei",
    "ahmet kaya", "emre aydin", "burak yilmaz", "fatma şahin", "fatma sahin", "ömer çelik", "oemer celik",
    "mehmet aydin", "hüseyin çelik", "huseyin celik",
}

STREETS = [
    "Lindenstraße", "Gartenweg", "Schulstraße", "Ahornweg", "Bahnhofstraße", "Bergstraße", "Kirchgasse",
    "Am Mühlbach", "Rosenstraße", "Birkenweg", "Wiesenstraße", "Feldstraße", "Goethestraße",
    "Schillerstraße", "Uhlandstraße", "Waldstraße", "Am Sportplatz", "Talstraße", "Ringstraße",
    "Eichendorffstraße", "Lessingstraße", "Kastanienallee", "Erlenweg", "Tulpenweg", "Mühlenweg",
    "Hohe Straße", "Fliederweg", "Brunnenstraße", "Sonnenstraße", "Ulmenweg",
]

CITIES = [  # (city, central postcode)
    ("Berlin", "10115"), ("Hamburg", "20095"), ("München", "80331"), ("Köln", "50667"),
    ("Stuttgart", "70173"), ("Düsseldorf", "40210"), ("Dortmund", "44135"), ("Essen", "45127"),
    ("Leipzig", "04109"), ("Dresden", "01067"), ("Hannover", "30159"), ("Nürnberg", "90402"),
    ("Duisburg", "47051"), ("Bochum", "44787"), ("Wuppertal", "42103"), ("Bielefeld", "33602"),
    ("Bonn", "53111"), ("Münster", "48143"), ("Mannheim", "68159"), ("Karlsruhe", "76133"),
    ("Augsburg", "86150"), ("Wiesbaden", "65183"), ("Mainz", "55116"), ("Kassel", "34117"),
    ("Bremen", "28195"), ("Kiel", "24103"), ("Magdeburg", "39104"), ("Erfurt", "99084"),
    ("Chemnitz", "09111"), ("Heidelberg", "69117"), ("Regensburg", "93047"), ("Würzburg", "97070"),
    ("Osnabrück", "49074"), ("Saarbrücken", "66111"), ("Ulm", "89073"), ("Gelsenkirchen", "45879"),
]

EMPLOYERS = [  # invented; legal forms vary on purpose (scoring ignores them)
    "Kranich Logistik GmbH", "Bäckerei Lindner e.K.", "Pflegedienst Sonnenblick gGmbH",
    "Nordstern Gebäudereinigung GmbH", "Elektro Brandt GmbH & Co. KG", "Hotel Seeblick Herzog GmbH",
    "Spedition Falkner GmbH", "Gartenbau Eichhorn GmbH", "Malerbetrieb Kühn e.K.",
    "Autohaus Westerkamp GmbH", "Druckerei Feldmann KG", "Kita Regenbogenland gGmbH",
    "Metallbau Ostermann GmbH", "Café Mohnblume UG (haftungsbeschränkt)", "Seniorenheim Am Lindenhof gGmbH",
    "Frischmarkt Brückner OHG", "Sicherheitsdienst Wachtel GmbH", "Klarblick Reinigungsservice GmbH",
    "Möbelhaus Fichtner GmbH", "Physiotherapie Weidemann", "Lagerhaus Rabe GmbH", "Paketdienst Schwalbe GmbH",
    "Gasthaus Zum Kupferkessel GbR", "Bauunternehmen Hartwig GmbH & Co. KG", "Fahrradwerkstatt Speiche e.K.",
    "Wäscherei Blütenweiß GmbH", "Getränkehandel Quellmann KG", "Fleischerei Rotermund e.K.",
    "Hausmeisterservice Kowalke GmbH", "Lebensmittel Grünhof AG", "Textilpflege Seidel GmbH",
    "Pizzeria Vesuvio Dal Ponte GbR", "Zahnlabor Albrecht & Söhne GmbH", "Callcenter Fernsprech Nord GmbH",
    "Altenpflege Herbstlicht gGmbH", "Gemüsebau Möhrenfeld GmbH", "Taxiunternehmen Lotsenruf GmbH",
    "Schreinerei Holzwurm Meyerhoff e.K.", "Kantine Mittagstisch Sommer GmbH", "Umzüge Packesel GmbH",
]

LEGAL_FORMS = ["gmbh & co. kg", "ug (haftungsbeschränkt)", "ggmbh", "gmbh", "e.k.", "ohg", "gbr", "kg", "ag"]

# Self-correction and German-term options.
SELF_CORRECTION_FIELDS = ["kinder_unter_18", "personen_im_haushalt", "nettoeinkommen"]
GERMAN_TERMS_EXTRA = ["Jobcenter", "Lohnabrechnung", "Anmeldung"]   # each flagged household: Nettoeinkommen + one
GERMAN_TERMS_ALL = ["Nettoeinkommen", "Jobcenter", "Lohnabrechnung", "Anmeldung", "Wohnberechtigungsschein", "WBS"]

# Solar Hijri month names. Afghanistan: Dari zodiac names (Pashto names in Pashto messages);
# Iran: Persian names. Latin forms are the usual transliterations.
SOLAR_MONTHS = {
    "afghan": {
        "native": ["حمل", "ثور", "جوزا", "سرطان", "اسد", "سنبله", "میزان", "عقرب", "قوس", "جدی", "دلو", "حوت"],
        "latin": ["Hamal", "Saur", "Jawza", "Saratan", "Asad", "Sunbula", "Mizan", "Aqrab", "Qaws", "Jadi",
                  "Dalw", "Hut"],
        "arabic": ["الحمل", "الثور", "الجوزاء", "السرطان", "الأسد", "السنبلة", "الميزان", "العقرب", "القوس",
                   "الجدي", "الدلو", "الحوت"],
    },
    "pashto": {
        "native": ["وری", "غویی", "غبرګولی", "چنګاښ", "زمری", "وږی", "تله", "لړم", "لیندۍ", "مرغومی",
                   "سلواغه", "کب"],
        "latin": ["Wray", "Ghwayay", "Gharguli", "Changakh", "Zmaray", "Wagay", "Tala", "Laram", "Lindai",
                  "Marghumay", "Salwagha", "Kab"],
    },
    "iranian": {
        "native": ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی",
                   "بهمن", "اسفند"],
        "latin": ["Farvardin", "Ordibehesht", "Khordad", "Tir", "Mordad", "Shahrivar", "Mehr", "Aban", "Azar",
                  "Dey", "Bahman", "Esfand"],
    },
}

# Transliteration variants accepted by the message check (Latin, lower case, no diacritics;
# Cyrillic is transliterated to Latin before matching). Index = month - 1.
SOLAR_VARIANTS = {
    "afghan": [
        ["hamal", "hamel", "khamal", "gamal"], ["saur", "sawr", "sour", "sor", "sevr", "savr"],
        ["jawza", "jauza", "jowza", "jauzaa", "dschausa", "dschawza", "djawza", "dzhauza", "dzhavza", "cevza"],
        ["saratan", "seretan", "saraton"], ["asad", "esed", "asat"],
        ["sunbula", "sonbola", "sombola", "sumbula", "sunbule", "sunbulah", "sonbula"],
        ["mizan", "misan", "mezan"], ["aqrab", "akrab", "akrep", "aghrab"],
        ["qaws", "qaus", "kaus", "kavs", "gaws", "qows", "qous"],
        ["jadi", "dschadi", "djadi", "dzhadi", "cedi", "jaddi", "jady", "dzhaddi"],
        ["dalw", "dalv", "delv", "dalu"], ["hut", "hoot", "hout", "khut", "hud"],
    ],
    "pashto": [
        ["wray", "wrai", "vray", "vrai", "wari"], ["ghwayay", "ghwayai", "ghwaye", "gwayai", "ghwayi"],
        ["gharguli", "ghbargolay", "ghbargolai", "gbargolai", "ghbargoli", "ghbargholay"],
        ["changakh", "changash", "chungash", "tschangasch", "changakh"], ["zmaray", "zmarai", "zmari"],
        ["wagay", "wagai", "wazhay", "wazhai", "wazgai", "wazhi"], ["tala"], ["laram", "larram"],
        ["lindai", "linday", "lindei", "lindi"], ["marghumay", "marghumai", "marghomay", "margumai"],
        ["salwagha", "salwaga", "salwagah", "salwaghah"], ["kab"],
    ],
    "iranian": [
        ["farvardin", "farwardin", "ferverdin", "farvardine"],
        ["ordibehesht", "ordibehescht", "ordibehest", "ardibehesht", "ordibekhesht", "ordibeheşt"],
        ["khordad", "chordad", "hordad", "khurdad", "khordaad"], ["tir"],
        ["mordad", "amordad", "mordaad", "murdad"],
        ["shahrivar", "schahriwar", "schahrivar", "sehriver", "shakhrivar", "shahriwar"],
        ["mehr", "mihr", "mekhr"], ["aban", "abaan"], ["azar", "azer", "adhar", "ozar"],
        ["dey", "dei", "dai"], ["bahman", "behmen", "bakhman"], ["esfand", "isfand", "esfend", "esfand"],
    ],
}

# Gregorian month names per message language, used to find dates written with a month word.
# Arabic-script entries are matched after letter normalization (see checks.norm_arabic).
GREGORIAN_MONTHS = {
    "de": [["januar", "jan"], ["februar", "feb"], ["märz", "maerz", "mrz"], ["april", "apr"], ["mai"],
           ["juni", "jun"], ["juli", "jul"], ["august", "aug"], ["september", "sep", "sept"],
           ["oktober", "okt"], ["november", "nov"], ["dezember", "dez"]],
    "en": [["january", "jan"], ["february", "feb"], ["march", "mar"], ["april", "apr"], ["may"],
           ["june", "jun"], ["july", "jul"], ["august", "aug"], ["september", "sep", "sept"],
           ["october", "oct"], ["november", "nov"], ["december", "dec"]],
    "tr": [["ocak"], ["şubat", "subat"], ["mart"], ["nisan"], ["mayıs", "mayis"], ["haziran"], ["temmuz"],
           ["ağustos", "agustos"], ["eylül", "eylul"], ["ekim"], ["kasım", "kasim"], ["aralık", "aralik"]],
    "ru": [["январь", "января"], ["февраль", "февраля"], ["март", "марта"], ["апрель", "апреля"],
           ["май", "мая"], ["июнь", "июня"], ["июль", "июля"], ["август", "августа"],
           ["сентябрь", "сентября"], ["октябрь", "октября"], ["ноябрь", "ноября"], ["декабрь", "декабря"]],
    "uk": [["січень", "січня"], ["лютий", "лютого"], ["березень", "березня"], ["квітень", "квітня"],
           ["травень", "травня"], ["червень", "червня"], ["липень", "липня"], ["серпень", "серпня"],
           ["вересень", "вересня"], ["жовтень", "жовтня"], ["листопад", "листопада"], ["грудень", "грудня"]],
    "ar": [["يناير", "كانون الثاني"], ["فبراير", "شباط"], ["مارس", "آذار"], ["أبريل", "ابريل", "إبريل", "نيسان"],
           ["مايو", "أيار"], ["يونيو", "يونيه", "حزيران"], ["يوليو", "يوليه", "تموز"], ["أغسطس", "آب"],
           ["سبتمبر", "أيلول"], ["أكتوبر", "تشرين الأول"], ["نوفمبر", "تشرين الثاني"], ["ديسمبر", "كانون الأول"]],
    "fa": [["ژانویه", "ژانویهٔ", "جنوری"], ["فوریه", "فبروری"], ["مارس", "مارچ"], ["آوریل", "اپریل"],
           ["مه", "می", "مئی"], ["ژوئن", "جون"], ["ژوئیه", "جولای"], ["اوت", "آگوست", "اگست"],
           ["سپتامبر", "سپتمبر"], ["اکتبر", "اکتوبر"], ["نوامبر", "نومبر"], ["دسامبر", "دسمبر"]],
}
GREGORIAN_MONTHS["prs"] = GREGORIAN_MONTHS["fa"]
GREGORIAN_MONTHS["ps"] = [m + extra for m, extra in zip(GREGORIAN_MONTHS["fa"], [
    ["جنوري"], ["فبروري"], [], ["اپرېل"], ["مۍ", "مئ"], [], [], ["اګست"], [], [], [], []])]

GERMAN_NUMBER_WORDS = {
    "null": 0, "keine": 0, "keinen": 0, "kein": 0, "eins": 1, "ein": 1, "eine": 1, "einen": 1, "einem": 1,
    "einer": 1, "zwei": 2, "drei": 3, "vier": 4, "fünf": 5, "sechs": 6, "sieben": 7, "acht": 8, "neun": 9,
    "zehn": 10, "elf": 11, "zwölf": 12, "zweit": 2, "dritt": 3, "viert": 4, "fünft": 5, "sechst": 6, "siebt": 7,
}
