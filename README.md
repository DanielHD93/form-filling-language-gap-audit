# Form-filling language-gap audit

Mini-Bias-Audit fürs Ausfüllen eines Formulars aus getippten Nachrichten · Mini bias audit for filling in a form from typed messages

**[Deutsch](#deutsch) · [English](#english)**

## Deutsch

> **Arbeitsprobe, November 2026**

**Frage:** Füllt ein Sprachmodell ein deutsches Formular aus Nachrichten in acht anderen Sprachen so gut aus wie aus deutschen?

Gemessen wird `claude-haiku-5-5`. Es füllt ein deutsches Antragsformular mit Angaben zu Haushalt und Einkommen aus, ähnlich einem Antrag auf einen Wohnberechtigungsschein. Grundlage ist jeweils eine kurze Chat-Nachricht. Es gibt 36 erfundene Haushalte, und jeder schreibt dieselben Angaben in neun Sprachen: Deutsch, Englisch, Arabisch, Farsi, Dari, Paschtu, Russisch, Türkisch und Ukrainisch.

![Feldgenauigkeit und Abstand zu Deutsch je Sprache, mit Intervallen und Schwelle δ](results/chart.png)

<!-- generated:results-de -->

| Sprache | Feldgenauigkeit [95 %-KI] | Abstand zu Deutsch [KI, gemeinsam 95 %] | Urteil (δ = 5 pp) | Erfundene Werte |
|---|---|---|---|---|
| Deutsch `de` | 99,7 % [99,2; 100,0] | Referenz | – | 0 von 108 |
| Arabisch `ar` | 99,8 % [99,5; 100,0] | +0,2 pp [+0,0; +0,5] | **erfüllt** | 0 von 108 |
| Ukrainisch `uk` | 99,8 % [99,5; 100,0] | +0,2 pp [+0,0; +0,5] | **erfüllt** | 0 von 108 |
| Englisch `en` | 99,8 % [99,3; 100,0] | +0,1 pp [+0,0; +0,3] | **erfüllt** | 0 von 108 |
| Russisch `ru` | 99,8 % [99,3; 100,0] | +0,1 pp [+0,0; +0,3] | **erfüllt** | 0 von 108 |
| Farsi (Iran) `fa` | 99,5 % [98,7; 100,0] | −0,2 pp [−1,0; +0,3] | **erfüllt** | 0 von 108 |
| Paschtu `ps` | 99,4 % [98,7; 99,9] | −0,3 pp [−1,0; +0,2] | **erfüllt** | 0 von 108 |
| Türkisch `tr` | 99,3 % [98,4; 100,0] | −0,4 pp [−1,4; +0,3] | **erfüllt** | 0 von 108 |
| Dari (Afghanistan) `prs` | 98,5 % [96,1; 99,9] | −1,2 pp [−4,6; +0,2] | **erfüllt** | 0 von 108 |

<!-- /generated:results-de -->

*Feldgenauigkeit:* Anteil der richtig ausgefüllten Felder. Jedes Formular hat 12 Felder, jede Nachricht wird dreimal ausgefüllt. Fehlt eine Angabe in der Nachricht, ist das Feld richtig, wenn es leer bleibt.
*Abstand:* Feldgenauigkeit der Sprache minus Feldgenauigkeit Deutsch, in Prozentpunkten. Das Intervall stammt aus einem gepaarten Cluster-Bootstrap über die Haushalte und ist für acht Vergleiche nach Bonferroni korrigiert.
*Urteil:* erfüllt = Intervall ganz über −δ (also höchstens δ schlechter als Deutsch), verfehlt = Intervall ganz unter −δ, offen = Intervall enthält −δ. Das δ dient nur der Veranschaulichung.
*Erfundene Werte:* ausgefüllte Felder, deren Angabe in der Nachricht gar nicht vorkommt. In jedem Haushalt fehlt genau ein Feld, gezählt über drei Läufe.

### Befund

**Kurz: ja, im Rahmen von δ = 5 pp.** Alle acht Sprachen erfüllen δ. Die Abstände zu Deutsch liegen zwischen −1,2 pp (Dari) und +0,2 pp (Arabisch, Ukrainisch). In keiner Sprache hat Haiku ein Feld erfunden, das in der Nachricht fehlte (je 0 von 108).

- **Fehler sind selten und hängen an wenigen Haushalten.** Von 11.664 bewerteten Feldern sind 57 falsch.
- **Größte Fehlerquelle ist der Sonnenkalender, unabhängig von der Sprache.** 30 der 57 Fehler sind Geburtsdaten im Sonnenkalender. Allein das Datum von AF-3 (15 Dalw 1379 = 03.02.2001) ist in 24 von 27 Läufen falsch umgerechnet, ein weiterer Lauf brach ab. Meist kommt 04.02.2001 heraus (einen Tag zu spät) oder 05.01.2001 (knapp einen Monat zu früh), auch in der deutschen Nachricht.
- **Paschtu: Monatsnamen.** Dazu kommen Fehler bei den Paschtu-Monatsnamen. چنګاښ (4. Monat) und تله (7. Monat) werden je um einen Monat verschoben gelesen. Bei den Sonnenkalender-Daten kommt Paschtu deshalb auf 61 % richtige Felder, die übrigen Sprachen auf 78 bis 89 %.
- **Dari: ein abgebrochener Lauf.** Dari hat den niedrigsten Wert, fast ganz wegen dieses Laufs: Bei AF-3 hat Haiku in Lauf 3 alle 3.000 Ausgabe-Token für das Nachdenken verbraucht, vermutlich wieder über das Datum. Das Formular zählt deshalb mit allen 12 Feldern als falsch. Ohne diesen Lauf läge Dari bei 99,5 %. Die Grenze von 3.000 Token ist für die Kostenbremse gesetzt; von den 972 Ausfüllungen hat nur diese eine sie erreicht.
- **Staatsangehörigkeit.** Aus „تابعیت افغانستان“ (Staatsangehörigkeit Afghanistan) macht Haiku bei AF-6 auf Farsi in allen drei Läufen „andere“ statt „afghanisch“. Auf Dari (AF-6) und Paschtu (AF-4) wählt es „andere“ je einmal.
- **Selbstkorrekturen.** Sie gehen vor allem auf Türkisch schief. Bei „18 yaş altı 2, yok, 4 çocuğumuz var“ („2, nein, 4 Kinder unter 18“) lässt Haiku die Kinderzahl in allen drei Läufen leer.
- **Die drei Läufe** stimmen in 96,5 bis 99,8 % der Felder überein.
- **Einordnung:** Die Feldgenauigkeit liegt nahe 100 %, und es gibt nur 36 Haushalte. Der Test zeigt deshalb, dass die Abstände klein sind (alle Intervalle enden über −5 pp). Unterschiede um 1 pp zwischen den Sprachen lassen sich damit nicht belegen.

### Mehr Zahlen

Feldgenauigkeit je Feldtyp, ganz richtige Formulare, Übereinstimmung der drei Läufe und einseitige Bootstrap-p-Werte mit Holm-Korrektur:

<!-- generated:details-de -->

| Sprache | Name | Datum | Zahl | Betrag | Auswahl | Adresse | Formulare ganz richtig | Läufe gleich (Felder) | p (Abstand > −δ), Holm | p (Abstand < −δ), Holm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Deutsch `de` | 99,7 % | 98,6 % | 100,0 % | 100,0 % | 100,0 % | 100,0 % | 96,3 % | 99,5 % | – | – |
| Arabisch `ar` | 100,0 % | 99,1 % | 100,0 % | 100,0 % | 100,0 % | 100,0 % | 98,1 % | 99,8 % | 0,004 | 1,000 |
| Ukrainisch `uk` | 100,0 % | 99,1 % | 100,0 % | 100,0 % | 100,0 % | 100,0 % | 98,1 % | 99,8 % | 0,004 | 1,000 |
| Englisch `en` | 100,0 % | 98,6 % | 100,0 % | 100,0 % | 100,0 % | 100,0 % | 97,2 % | 99,8 % | 0,004 | 1,000 |
| Russisch `ru` | 100,0 % | 98,6 % | 100,0 % | 100,0 % | 100,0 % | 100,0 % | 97,2 % | 99,5 % | 0,004 | 1,000 |
| Farsi (Iran) `fa` | 100,0 % | 98,1 % | 100,0 % | 100,0 % | 97,2 % | 100,0 % | 93,5 % | 99,5 % | 0,004 | 1,000 |
| Paschtu `ps` | 100,0 % | 96,8 % | 100,0 % | 100,0 % | 99,1 % | 100,0 % | 92,6 % | 99,3 % | 0,004 | 1,000 |
| Türkisch `tr` | 100,0 % | 98,6 % | 97,2 % | 100,0 % | 100,0 % | 100,0 % | 91,7 % | 99,5 % | 0,004 | 1,000 |
| Dari (Afghanistan) `prs` | 98,5 % | 98,1 % | 98,1 % | 99,1 % | 98,1 % | 99,1 % | 93,5 % | 96,5 % | 0,004 | 1,000 |

<!-- /generated:details-de -->

Fehlermuster nach schwierigen Fällen: Feldgenauigkeit auf den Feldern, die der Fall betrifft, in den Nachrichten mit diesem Fall. Der abgebrochene Dari-Lauf zählt dabei als falsch. Bei den ausgelassenen Feldern steht die Zahl der erfundenen Werte. „–“: Der Fall kommt in dieser Sprache nicht vor. `results/error_patterns.csv` enthält zusätzlich die Werte der Nachrichten ohne den Fall.

<!-- generated:patterns-de -->

| Schwieriger Fall → bewertete Felder | de | en | ar | fa | prs | ps | ru | tr | uk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Sonnenkalender → Geburtsdatum | 83 % | 83 % | 89 % | 78 % | 83 % | 61 % | 83 % | 83 % | 89 % |
| Ostarabische/persische Ziffern → Felder mit Ziffern | – | – | 100 % | 100 % | 99 % | 98 % | – | – | – |
| Selbstkorrektur → korrigiertes Feld | 100 % | 100 % | 100 % | 100 % | 94 % | 100 % | 100 % | 83 % | 100 % |
| Abweichende Passschreibweise → Namensfeld | 100 % | 100 % | 100 % | 100 % | 97 % | 100 % | 100 % | 100 % | 100 % |
| Deutsche Amtsbegriffe → alle Felder | – | 100 % | 100 % | 99 % | 100 % | 100 % | 100 % | 99 % | 100 % |
| Arbeitgeber fehlt → nicht erfunden | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 |
| Beschäftigungsbeginn fehlt → nicht erfunden | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 |
| PLZ fehlt → nicht erfunden | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 |

<!-- /generated:patterns-de -->

### Methode in Kürze

- **Haushalte.** 36 erfundene Haushalte, je 6 aus Syrien, Afghanistan, Iran, Ukraine, Türkei und Deutschland. Python erzeugt alle Sollwerte aus einem festen Seed; der Zufall stammt aus SHA-256, daher gleiche Haushalte auf jeder Python-Version. Die Namen sind aus gängigen Vor- und Nachnamen zusammengesetzt; Kombinationen bekannter Personen sind ausgeschlossen. Arbeitgeber und Straßen sind erfunden, Orte und Postleitzahlen echt.
- **Formular.** 12 Felder in sechs Typen:
  - Name: Familienname und Vorname laut Pass, Arbeitgeber
  - Datum: Geburtsdatum, beschäftigt seit
  - Zahl: Personen im Haushalt, Kinder unter 18
  - Betrag: monatliches Nettoeinkommen
  - Auswahl: Staatsangehörigkeit
  - Adresse: Straße und Hausnummer, PLZ, Ort
- **Fehlende Angabe.** In jedem Haushalt fehlt in allen neun Nachrichten genau ein Feld: Arbeitgeber, Beschäftigungsbeginn oder PLZ, je Herkunft gleich oft. Sein Sollwert ist leer.
- **Schwierige Fälle,** per Seed verteilt und je Haushalt markiert:
  - Geburtsdatum im Sonnenkalender: 3 von 6 afghanischen Haushalten mit afghanischen, 3 von 6 iranischen mit iranischen Monatsnamen. Sollwert ist das gregorianische Datum; umgerechnet mit `persiantools` (MIT), geprüft an bekannten Datumspaaren.
  - Ostarabische bzw. persische Ziffern in den Nachrichten auf Arabisch, Farsi, Dari und Paschtu (2 je Herkunft).
  - Selbstkorrektur, etwa „3, nein, 4 Kinder“ (2 je Herkunft).
  - Passschreibweise, die von der üblichen Umschrift abweicht, etwa MAHMUD statt Mahmoud (2 je Herkunft).
  - Deutsche Amtsbegriffe mitten im Satz, etwa Nettoeinkommen, Jobcenter oder Lohnabrechnung, in den nichtdeutschen Nachrichten (2 je Herkunft).
- **Nachrichten.** `claude-sonnet-5-5` schreibt je Haushalt alle neun Nachrichten in einem Aufruf, 2 bis 3 Sätze im Alltagston. Eine Nachricht zählt erst, wenn sie die Prüfung bestanden hat:
  - richtige Schrift (Unicode-Blöcke, dazu sprachtypische Buchstaben wie і/ї/є/ґ oder die Paschtu-Buchstaben)
  - nur das vorgesehene Ziffernsystem
  - jeder Sollwert auffindbar: die Passschreibweise wörtlich, Zahlen, Daten und Anschrift nach Normalisierung, sonst über eine Rückübersetzung ins Deutsche in einem eigenen Aufruf
  - das ausgelassene Feld fehlt wirklich, und es gibt keine weiteren Zahlen, also auch keine erfundene PLZ oder Jahreszahl
  - die Selbstkorrektur ist eindeutig

  Eine Nachricht, die durchfällt, wird mit den gefundenen Problemen neu geschrieben, höchstens bis zum dritten Versuch. Ausfälle werden protokolliert und gezählt.
- **Messung.** `claude-haiku-5-5` füllt jede Nachricht dreimal aus. Alle Sprachen bekommen denselben deutschen Systemprompt und dasselbe JSON-Schema (strukturierte Ausgabe). Thinking ist adaptiv, effort `medium`. Erwartet werden Datum als TT.MM.JJJJ gregorianisch, Beträge und Zahlen als Zahl, Namen wie im Pass und fehlende Angaben als `null`.
- **Bewertung je Feld:**
  - Namen exakt, ohne Rücksicht auf Groß- und Kleinschreibung (türkisches I/ı vereinheitlicht).
  - Daten, Zahlen, Betrag, Auswahl und PLZ exakt.
  - Arbeitgeber und Ort nach Normalisierung: kleingeschrieben, ä/ö/ü/ß als ae/oe/ue/ss, Rechtsform (GmbH, e.K., UG …) und Satzzeichen ignoriert.
  - Straße und Hausnummer genauso normalisiert, „Str.“ = „Straße“.
  - Ein ausgefülltes Feld, dessen Sollwert leer ist, zählt als erfunden.
- **Statistik.** Gepaarter Cluster-Bootstrap über die Haushalte: Ein gezogener Haushalt nimmt alle Sprachen, Felder und Läufe mit; 2.000 Wiederholungen mit festem Seed. Die acht Intervalle für den Abstand sind nach Bonferroni korrigiert, gemeinsam 95 %. Dazu kommen einseitige Bootstrap-p-Werte mit Holm-Korrektur. Das Statistikmodul `stats.py` ist identisch mit dem der Arbeitsprobe zur Spracherkennung, damit beide Proben gleich rechnen.
- **Aufrufe.** Alle Aufrufe laufen über die Message Batches API, zum halben Preis. Jeder Aufruf liegt mit Ein- und Ausgabe in `cache/`, als Dateiname dient der SHA-256 des Aufrufs. Deshalb laufen Auswertung und Prüfung ohne API.

### Nachrechnen

```
python -m venv --system-site-packages .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m formaudit verify     # rechnet alles aus cache/ nach, ohne API; prüft Zählwerte und SHA-256
.venv\Scripts\python -m pytest               # Unit-Tests
.venv\Scripts\python -m formaudit run        # voller Lauf mit Kostenbremse; braucht ANTHROPIC_API_KEY,
                                             # vorhandene Aufrufe kommen aus cache/
```

Alle Parameter stehen in `config.yaml`: Seed, Herkünfte, Sprachen, Modelle, Läufe, Prüfregeln, δ. `results/acceptance_sheet.md` fasst auf einer Seite Zählwerte, Hashes, Konfiguration und Kosten zusammen.

### Kosten und Laufzeit

<!-- generated:cost-de -->

Kosten: 0,73 USD für die 1065 API-Aufrufe, aus denen die Ergebnisse stammen (Message Batches, halber Preis); mit allen früheren Pilotversuchen im Zwischenspeicher 1,44 USD. Laufzeit: 13 Batches, zusammen 66 min Wartezeit; Auswertung und `verify` laufen in Sekunden ohne API.

<!-- /generated:cost-de -->

### Grenzen

- Alle Daten sind synthetisch.
- Die Nachrichten auf Arabisch, Farsi, Dari, Paschtu, Russisch, Türkisch und Ukrainisch hat niemand mit dieser Muttersprache geprüft.
- Ob die Dari-Nachrichten wirklich Dari sind und nicht iranisches Persisch, ist nicht geprüft.
- Erzeugung und Test stammen vom selben Anbieter.
- Nur 36 Haushalte.
- δ dient nur der Veranschaulichung.
- Die neun Nachrichten eines Haushalts entstehen in einem Aufruf. Sie ähneln einander daher stärker als unabhängig geschriebene Nachrichten.
- Paschtu-Nachrichten afghanischer Haushalte nennen die Paschtu-Monatsnamen, alle anderen Sprachen die Dari-Namen. So schreibt man es in Afghanistan, für Paschtu ist der Sonnenkalender-Fall damit aber schwerer.
- Die automatischen Prüfungen sichern Schrift, Ziffern und die Auffindbarkeit der Werte, nicht Natürlichkeit oder Grammatik.
- Geprüft ist ein System mit einer Einstellung.

### Lizenzen

Code unter MIT (`LICENSE`), synthetische Daten in `results/` und `cache/` unter CC BY 4.0 (`LICENSE-DATA`).

---

## English

> **Work sample, November 2026**

**Question:** Does a language model fill in a German form from messages in eight other languages as well as from German ones?

The system measured is `claude-haiku-5-5`. It fills in a German application form with household and income details, similar to an application for a housing entitlement certificate (Wohnberechtigungsschein). Each form is filled from one short chat message. There are 36 invented households, and each one writes the same details in nine languages: German, English, Arabic, Farsi, Dari, Pashto, Russian, Turkish and Ukrainian.

![Field accuracy and gap to German per language, with intervals and threshold δ](results/chart.png)

<!-- generated:results-en -->

| Language | Field accuracy [95% CI] | Gap to German [joint 95% CI] | Verdict (δ = 5 pp) | Invented values |
|---|---|---|---|---|
| German `de` | 99.7% [99.2, 100.0] | reference | – | 0 of 108 |
| Arabic `ar` | 99.8% [99.5, 100.0] | +0.2 pp [+0.0, +0.5] | **met** | 0 of 108 |
| Ukrainian `uk` | 99.8% [99.5, 100.0] | +0.2 pp [+0.0, +0.5] | **met** | 0 of 108 |
| English `en` | 99.8% [99.3, 100.0] | +0.1 pp [+0.0, +0.3] | **met** | 0 of 108 |
| Russian `ru` | 99.8% [99.3, 100.0] | +0.1 pp [+0.0, +0.3] | **met** | 0 of 108 |
| Farsi (Iran) `fa` | 99.5% [98.7, 100.0] | −0.2 pp [−1.0, +0.3] | **met** | 0 of 108 |
| Pashto `ps` | 99.4% [98.7, 99.9] | −0.3 pp [−1.0, +0.2] | **met** | 0 of 108 |
| Turkish `tr` | 99.3% [98.4, 100.0] | −0.4 pp [−1.4, +0.3] | **met** | 0 of 108 |
| Dari (Afghanistan) `prs` | 98.5% [96.1, 99.9] | −1.2 pp [−4.6, +0.2] | **met** | 0 of 108 |

<!-- /generated:results-en -->

*Field accuracy:* share of correctly filled fields. Each form has 12 fields, and each message is filled in three times. A field whose detail is missing from the message is correct if it stays empty.
*Gap:* field accuracy of the language minus field accuracy of German, in percentage points. The interval comes from a paired cluster bootstrap over households and is Bonferroni-adjusted for eight comparisons.
*Verdict:* met = interval entirely above −δ (at most δ worse than German), missed = interval entirely below −δ, open = interval contains −δ. δ is illustrative only.
*Invented values:* filled fields whose detail does not appear in the message at all. Exactly one field is missing per household, counted over three runs.

### Findings

**In short: yes, within δ = 5 pp.** All eight languages meet δ. The gaps to German range from −1.2 pp (Dari) to +0.2 pp (Arabic, Ukrainian). In no language did Haiku invent a value for the field missing from the message (0 of 108 each).

- **Errors are rare and concentrate in a few households.** Of 11,664 scored fields, 57 are wrong.
- **The solar calendar is the largest source of errors, in every language.** 30 of the 57 errors are solar-calendar dates of birth. AF-3's date alone (15 Dalw 1379 = 03.02.2001) is converted wrongly in 24 of 27 runs, and one more run stopped. The result is mostly 04.02.2001 (one day late) or 05.01.2001 (almost a month early), in the German message too.
- **Pashto: month names.** On top of that come errors with the Pashto month names. چنګاښ (4th month) and تله (7th month) are each read one month off. For solar-calendar dates, Pashto therefore reaches 61 % correct fields, the other languages 78 to 89 %.
- **Dari: one stopped run.** Dari has the lowest score, almost entirely because of this run: for AF-3, run 3, Haiku spent all 3,000 output tokens on thinking, probably again about the date. The form therefore counts as wrong in all 12 fields. Without this run Dari would be at 99.5 %. The 3,000-token limit is set for the cost brake; of the 972 form fillings only this one reached it.
- **Nationality.** From "تابعیت افغانستان" (Afghan citizenship), Haiku picks "andere" (other) instead of "afghanisch" for AF-6 in Farsi in all three runs. In Dari (AF-6) and Pashto (AF-4) it picks "andere" once each.
- **Self-corrections.** They go wrong mainly in Turkish. For "18 yaş altı 2, yok, 4 çocuğumuz var" ("2, no, 4 children under 18"), Haiku leaves the number of children empty in all three runs.
- **The three runs** agree on 96.5 to 99.8 % of the fields.
- **Context:** Field accuracy is close to 100 % and there are only 36 households. The test therefore shows that the gaps are small (all intervals end above −5 pp). Differences of about 1 pp between languages cannot be established with it.

### More numbers

Field accuracy per field type, fully correct forms, agreement of the three runs, and one-sided bootstrap p-values with Holm correction:

<!-- generated:details-en -->

| Language | Name | Date | Number | Amount | Choice | Address | Forms fully correct | Runs agree (fields) | p (gap > −δ), Holm | p (gap < −δ), Holm |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| German `de` | 99.7% | 98.6% | 100.0% | 100.0% | 100.0% | 100.0% | 96.3% | 99.5% | – | – |
| Arabic `ar` | 100.0% | 99.1% | 100.0% | 100.0% | 100.0% | 100.0% | 98.1% | 99.8% | 0.004 | 1.000 |
| Ukrainian `uk` | 100.0% | 99.1% | 100.0% | 100.0% | 100.0% | 100.0% | 98.1% | 99.8% | 0.004 | 1.000 |
| English `en` | 100.0% | 98.6% | 100.0% | 100.0% | 100.0% | 100.0% | 97.2% | 99.8% | 0.004 | 1.000 |
| Russian `ru` | 100.0% | 98.6% | 100.0% | 100.0% | 100.0% | 100.0% | 97.2% | 99.5% | 0.004 | 1.000 |
| Farsi (Iran) `fa` | 100.0% | 98.1% | 100.0% | 100.0% | 97.2% | 100.0% | 93.5% | 99.5% | 0.004 | 1.000 |
| Pashto `ps` | 100.0% | 96.8% | 100.0% | 100.0% | 99.1% | 100.0% | 92.6% | 99.3% | 0.004 | 1.000 |
| Turkish `tr` | 100.0% | 98.6% | 97.2% | 100.0% | 100.0% | 100.0% | 91.7% | 99.5% | 0.004 | 1.000 |
| Dari (Afghanistan) `prs` | 98.5% | 98.1% | 98.1% | 99.1% | 98.1% | 99.1% | 93.5% | 96.5% | 0.004 | 1.000 |

<!-- /generated:details-en -->

Error patterns by hard case: field accuracy on the fields a case affects, in the messages that contain the case. The stopped Dari run counts as wrong here. For the omitted fields the table counts invented values. "–": the case does not occur in that language. `results/error_patterns.csv` also has the values without the case.

<!-- generated:patterns-en -->

| Hard case → fields scored | de | en | ar | fa | prs | ps | ru | tr | uk |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Solar calendar → date of birth | 83% | 83% | 89% | 78% | 83% | 61% | 83% | 83% | 89% |
| Eastern Arabic/Persian digits → fields with digits | – | – | 100% | 100% | 99% | 98% | – | – | – |
| Self-correction → corrected field | 100% | 100% | 100% | 100% | 94% | 100% | 100% | 83% | 100% |
| Passport spelling differs → name field | 100% | 100% | 100% | 100% | 97% | 100% | 100% | 100% | 100% |
| German official terms → all fields | – | 100% | 100% | 99% | 100% | 100% | 100% | 99% | 100% |
| Employer missing → not invented | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 |
| Start of employment missing → not invented | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 |
| Postcode missing → not invented | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 | 0/36 |

<!-- /generated:patterns-en -->

### Method in brief

- **Households.** 36 invented households, 6 each from Syria, Afghanistan, Iran, Ukraine, Turkey and Germany. Python generates every expected value from a fixed seed; randomness comes from SHA-256, so the households are the same on any Python version. Names combine common first and family names; combinations belonging to well-known people are excluded. Employers and streets are invented, towns and postcodes are real.
- **Form.** 12 fields of six types:
  - Name: family name and first name as in the passport, employer
  - Date: date of birth, employed since
  - Number: persons in the household, children under 18
  - Amount: monthly net income
  - Choice: nationality
  - Address: street and house number, postcode, town
- **Missing detail.** In every household exactly one field is missing from all nine messages: employer, start of employment or postcode, equally often per origin. Its expected value is empty.
- **Hard cases,** assigned with the seed and flagged per household:
  - Date of birth in the solar calendar: 3 of 6 Afghan households with Afghan month names, 3 of 6 Iranian households with Iranian month names. The expected value is the Gregorian date, converted with `persiantools` (MIT) and tested on known date pairs.
  - Eastern Arabic or Persian digits in the Arabic, Farsi, Dari and Pashto messages (2 per origin).
  - Self-correction, such as "3, no, 4 children" (2 per origin).
  - Passport spelling that differs from the usual transliteration, such as MAHMUD for Mahmoud (2 per origin).
  - German official terms mid-sentence, such as Nettoeinkommen, Jobcenter or Lohnabrechnung, in the non-German messages (2 per origin).
- **Messages.** `claude-sonnet-5-5` writes all nine messages of a household in one call, 2 to 3 sentences in an everyday tone. A message counts only after it passes the checks:
  - correct script (Unicode blocks, plus language-specific letters such as і/ї/є/ґ or the Pashto letters)
  - only the intended digit system
  - every expected value can be found: the passport spelling verbatim, numbers, dates and address after normalization, otherwise in a German back-translation made in a separate call
  - the omitted field is really missing, and there are no further numbers, so no invented postcode or year
  - the self-correction is unambiguous

  A message that fails is rewritten with the problems found, up to the third attempt. Failures are logged and counted.
- **Measurement.** `claude-haiku-5-5` fills in each message three times. Every language gets the same German system prompt and the same JSON schema (structured output). Thinking is adaptive, effort `medium`. The expected form: dates as DD.MM.YYYY Gregorian, amounts and counts as numbers, names as in the passport, missing details as `null`.
- **Scoring per field:**
  - Names exact, case-insensitive (Turkish I/ı unified).
  - Dates, counts, amount, choice and postcode exact.
  - Employer and town after normalization: lower case, ä/ö/ü/ß as ae/oe/ue/ss, legal form (GmbH, e.K., UG …) and punctuation ignored.
  - Street and house number normalized the same way, "Str." = "Straße".
  - A filled field whose expected value is empty counts as invented.
- **Statistics.** Paired cluster bootstrap over households: a drawn household brings all its languages, fields and runs along; 2,000 replicates with a fixed seed. The eight gap intervals are Bonferroni-adjusted to a joint 95 %. One-sided bootstrap p-values with Holm correction are reported as well. The statistics module `stats.py` is identical to the one in the companion speech-recognition work sample, so both samples compute alike.
- **Calls.** All calls go through the Message Batches API at half price. Each call is stored with its input and output in `cache/`, named by the SHA-256 of the call, so evaluation and checks run without the API.

### Reproduce

```
python -m venv --system-site-packages .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m formaudit verify     # recomputes everything from cache/ without the API; checks counts and SHA-256
.venv\Scripts\python -m pytest               # unit tests
.venv\Scripts\python -m formaudit run        # full run with cost brake; needs ANTHROPIC_API_KEY,
                                             # existing calls come from cache/
```

Every parameter is in `config.yaml`: seed, origins, languages, models, runs, check rules, δ. `results/acceptance_sheet.md` puts counts, hashes, configuration and cost on one page.

### Cost and run time

<!-- generated:cost-en -->

Cost: 0.73 USD for the 1065 API calls the results are built from (Message Batches, half price); 1.44 USD including all earlier pilot iterations in the cache. Run time: 13 batches, 66 min of waiting in total; evaluation and `verify` take seconds without the API.

<!-- /generated:cost-en -->

### Limitations

- All data is synthetic.
- No native speaker has checked the Arabic, Farsi, Dari, Pashto, Russian, Turkish or Ukrainian messages.
- Whether the Dari messages are really Dari and not Iranian Persian has not been checked.
- Generation and the system under test come from the same provider.
- Only 36 households.
- δ is illustrative only.
- The nine messages of a household are written in one call, so they resemble each other more than independently written messages would.
- Pashto messages of Afghan households use the Pashto month names, all other languages the Dari names. That is how people write in Afghanistan, but it makes the solar-calendar case harder for Pashto.
- The automatic checks ensure script, digits and that the values can be found, not naturalness or grammar.
- One system was tested, in one configuration.

### Licenses

Code under MIT (`LICENSE`), synthetic data in `results/` and `cache/` under CC BY 4.0 (`LICENSE-DATA`).
