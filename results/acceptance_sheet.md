# Abnahmeblatt · Acceptance sheet

Form-filling language-gap audit · 36 households × 9 languages · written 2026-11-27 00:36 UTC

## Zählwerte · Counts

| Sprache · language | Nachrichten · messages | bestanden · passed | Versuche · attempts | neu geschrieben · rewritten | rückübersetzt · back-translated | Formulare · forms |
|---|---:|---:|---:|---:|---:|---:|
| de | 36 | 36 | 36 | 0 | 0 | 108 |
| en | 36 | 36 | 42 | 5 | 0 | 108 |
| ar | 36 | 36 | 39 | 3 | 4 | 108 |
| fa | 36 | 36 | 58 | 21 | 0 | 108 |
| prs | 36 | 36 | 42 | 5 | 3 | 108 |
| ps | 36 | 36 | 39 | 3 | 1 | 108 |
| ru | 36 | 36 | 36 | 0 | 1 | 108 |
| tr | 36 | 36 | 36 | 0 | 0 | 108 |
| uk | 36 | 36 | 36 | 0 | 0 | 108 |

Households: **36** · messages: **324** (324 passed, 0 failed after 3 attempts) · form fillings: **972** (= passed messages × runs: haiku 3) · output status: max_tokens 1, ok 971

## Hashes (SHA-256)

| Datei · file | SHA-256 |
|---|---|
| `config.yaml` | `35e8df2d3384b3ee0fd8b6e6f953338ef4e0075b0fa5ffc00e1d1a97961cbc13` |
| `households.jsonl` | `b995529374e210a8a3314bddcb59731d1778ee2f241ff9720b91113331705e1a` |
| `messages.jsonl` | `47fb1ba955f44caec92ff85d2d884ddeb53af500e382224da62bdb635ee13cb8` |
| `extractions.jsonl` | `587d9596942119685d9d94fa72995141840df86c7c308a263da57ecfb6a528e7` |
| `summary.csv` | `2db0e2022ecad073e9c12043970481958e62008f5d6750c3ca65878297b49e4d` |
| `error_patterns.csv` | `754b7bbfebb2008be7aedef42e0097d73ab1e34dc05b0a75194fbbe4d22ecf52` |
| `cache (used calls)` | `7ec50bcd6b8522a3a96ff9bd97254dc12c2db204058d771f8bb3c7f3c85eb167` |

`cache (used calls)`: SHA-256 over the sorted lines "key SHA-256(record)" of the 1065 cache records the results are built from.

## Konfiguration · Configuration

- Seed 20261126; 6 households per origin (SY, AF, IR, UA, TR, DE); one omitted field per household (arbeitgeber, beschaeftigt_seit, plz)
- Generator `claude-sonnet-5-5` (thinking between_tools, effort medium): one call per household for all languages, failed messages rewritten one by one, at most 3 attempts; back-translation `claude-sonnet-5-5` only where the direct checks leave a value open
- System under test `claude-haiku-5-5` (haiku): 3 runs per message, thinking adaptive, effort medium, max_tokens 3000, JSON schema output, same German system prompt for all languages
- API mode: batch (Message Batches: half price)
- Statistics: paired cluster bootstrap over households, 2000 replicates, seed 12345; gap intervals Bonferroni-adjusted for 8 comparisons (joint 95 %); one-sided bootstrap p-values with Holm; δ = 5 pp (illustrative)

## Kosten · Cost

| Aufrufart · call kind | Aufrufe · calls | USD |
|---|---:|---:|
| backtranslate | 17 | 0.0278 |
| extract (claude-haiku-5-5) | 972 | 0.1536 |
| generate | 40 | 0.1012 |
| generate_household | 36 | 0.4518 |

Calls the results are built from: **1065**, **0.7344 USD** (Message Batches, half price; includes the mini-pilot households). All calls in `cache/`, including the earlier pilot iterations that are not part of the results: 1305 calls, 1.4450 USD.

## Laufzeit · Run time

- 13 Message Batches, together 66 min until results (waiting time at Anthropic; evaluation takes seconds)
