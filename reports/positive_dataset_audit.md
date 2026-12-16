# Positive dataset quality audit

This report is generated from the canonical and model-facing files in the complete positive Mathlib extraction.

## Outcome

**Structural quality gate: PASSED**

- 151,456 records from 9,511 completed proofs.
- 261 of 281 selected Mathlib files contributed records.
- 141,945 token-prefix records and 9,511 dedicated completion records.
- 980 distinct source contexts.

## Structural and leakage checks

| Check | Count |
|---|---:|
| Duplicate record IDs | 0 |
| Variant/parent mismatches | 0 |
| Declaration metadata conflicts | 0 |
| Canonical/training mismatches | 0 |
| Proofs without exactly one completion | 0 |
| Identical inputs with conflicting targets | 0 |
| Records in conflicting-input groups | 0 |

The canonical annotations were also re-derived from Lean output, and every training record was independently reconstructed from its canonical record.

## Findings requiring sampling decisions

- **Extreme targets:** 2 records exceed one million target characters. They come from a truncated repeating tactic and should be filtered or capped before training.
- **Error-heavy prefixes:** 76.5% of records have a derived error status. This is a consequence of sampling after every token, including tokens inside unfinished syntax.
- **Ubiquitous diagnostics:** 0 records have no Lean diagnostics. `<MISSING_END>` occurs in 90.1% of records and `<EOF_WHITESPACE>` in 93.7%.
- **Area imbalance:** the largest area, `nat`, supplies 30.4% of all records, while `bool` and `finite` supply 0.9%.
- **Long-proof weighting:** the median proof contributes 7 prefixes, while the largest contributes 446. Collecting every prefix therefore gives long proofs much more weight.

These are not extraction failures: they are choices to resolve when creating the final sampled training set.

## State composition

| Derived state | Records | Share |
|---|---:|---:|
| error | 115,876 | 76.5% |
| complete | 19,107 | 12.6% |
| incomplete | 16,425 | 10.8% |
| open | 48 | 0.0% |

These labels are analysis-only. They are never included in model-facing training records.

| Lean-output shape | Records | Share |
|---|---:|---:|
| goals with errors | 74,505 | 49.2% |
| errors without goals | 57,796 | 38.2% |
| no goals no errors | 19,107 | 12.6% |
| goals without errors | 48 | 0.0% |

A token prefix can already close a proof; therefore the number of records with no goals is larger than the number of dedicated completion records. Errors here usually describe a truncated prefix of an ultimately valid proof, not a corrupted source theorem.

## Mathematical-area balance

| Area | Files used/selected | Proofs | Prefixes | Completions | Records | Share |
|---|---:|---:|---:|---:|---:|---:|
| bool | 4/4 | 85 | 460 | 85 | 545 | 0.4% |
| finite | 5/8 | 53 | 695 | 53 | 748 | 0.5% |
| finset | 42/43 | 1,721 | 19,817 | 1,721 | 21,538 | 14.2% |
| fintype | 24/28 | 410 | 6,961 | 410 | 7,371 | 4.9% |
| int | 21/22 | 404 | 8,648 | 404 | 9,052 | 6.0% |
| interval | 16/16 | 1,298 | 13,522 | 1,298 | 14,820 | 9.8% |
| logic | 46/50 | 1,678 | 18,114 | 1,678 | 19,792 | 13.1% |
| nat | 63/66 | 1,460 | 44,575 | 1,460 | 46,035 | 30.4% |
| set | 40/44 | 2,402 | 29,153 | 2,402 | 31,555 | 20.8% |

## Size distributions

- Model input characters: mean 595.875; median 532; p95 1,098; maximum 2,728.
- Target characters: mean 532.419; median 392; p95 1,070; maximum 3,536,570.
- Source-context characters: mean 331.271; median 313; p95 603; maximum 1,047.
- Current-declaration prefix characters: mean 264.604; median 186; p95 722; maximum 2,321.
- Records per proof: mean 15.924; median 8; p95 58; maximum 447.

These are character counts, not model-token counts; tokenizer-specific lengths belong in the later model-selection stage.

### Longest targets

| Declaration | Cursor | Goals | Target characters |
|---|---:|---:|---:|
| `BijOn.insert_iff` | 106 | 22,102 | 3,536,570 |
| `BijOn.insert_iff` | 107 | 22,097 | 3,535,770 |
| `Ioc_union_Ico_eq_Ioo` | 37 | 0 | 48,867 |
| `Icc_union_Ioo_eq_Ico` | 39 | 0 | 48,867 |
| `Ioc_union_Ioo_eq_Ioo` | 37 | 0 | 48,796 |
| `Icc_union_Ico_eq_Ico` | 37 | 0 | 48,796 |
| `Ioo_union_Ico_eq_Ioo` | 37 | 0 | 48,796 |
| `Ioc_union_Ioc_eq_Ioc` | 37 | 0 | 48,796 |
| `Ioc_union_Icc_eq_Ioc` | 37 | 0 | 48,796 |
| `Icc_union_Ioc_eq_Icc` | 39 | 0 | 48,796 |

The two largest records alone contain 8.8% of all target characters in the corpus.

## Repetition

- Unique model inputs: 151,456.
- Repeated input occurrences beyond the first: 0.
- Exact duplicate input/target pairs beyond the first: 0.
- Unique targets: 73,420.

Repeated targets such as `<NO_GOALS>` are expected. Exact duplicate pairs are reported for later sampling decisions; conflicting targets for one exact input would fail the quality gate.

## Largest modules

| Module | Records |
|---|---:|
| `Mathlib.Data.Set.Function` | 5,136 |
| `Mathlib.Data.Set.Image` | 3,681 |
| `Mathlib.Logic.Function.Basic` | 3,288 |
| `Mathlib.Data.Set.Prod` | 3,190 |
| `Mathlib.Data.Finset.Card` | 3,081 |
| `Mathlib.Order.Interval.Finset.Basic` | 2,795 |
| `Mathlib.Data.Nat.Factorization.Basic` | 2,636 |
| `Mathlib.Logic.Relation` | 2,621 |
| `Mathlib.Data.Nat.Totient` | 2,548 |
| `Mathlib.Data.Set.Lattice` | 2,483 |
| `Mathlib.Logic.Basic` | 2,437 |
| `Mathlib.Data.Nat.Squarefree` | 2,312 |
| `Mathlib.Data.Nat.Digits.Lemmas` | 2,311 |
| `Mathlib.Data.Nat.Choose.Basic` | 2,238 |
| `Mathlib.Order.Interval.Set.LinearOrder` | 2,151 |

## Most common diagnostic first lines

### error

| First line | Count |
|---|---:|
| `unsolved goals` | 68,467 |
| `unexpected end of input; expected ']'` | 23,909 |
| `unexpected end of input` | 17,920 |
| `unexpected end of input; expected '⟩'` | 15,488 |
| `unexpected end of input; expected ')', ',' or ':'` | 14,268 |
| `Type mismatch` | 9,390 |
| `Missing cases:` | 5,781 |
| `Application type mismatch: The argument` | 5,493 |
| `unexpected end of input; expected '↦', '=>'` | 4,535 |
| `unexpected end of input; expected ')', '↑', '↥' or '⇑'` | 3,615 |

### information

| First line | Count |
|---|---:|
| `Goals accomplished!` | 19,155 |
| `Try this:` | 12 |

### warning

| First line | Count |
|---|---:|
| `unclosed sections or namespaces; expected: '` | 136,478 |
| `'' starts on column 8, but all commands should start at the beginning of the line.` | 3,757 |
| `'' starts on column 6, but all commands should start at the beginning of the line.` | 3,572 |
| `'' starts on column 11, but all commands should start at the beginning of the line.` | 3,458 |
| `'' starts on column 13, but all commands should start at the beginning of the line.` | 3,311 |
| `'' starts on column 9, but all commands should start at the beginning of the line.` | 3,122 |
| `'' starts on column 7, but all commands should start at the beginning of the line.` | 3,099 |
| `'' starts on column 10, but all commands should start at the beginning of the line.` | 2,957 |
| `'' starts on column 15, but all commands should start at the beginning of the line.` | 2,668 |
| `'' starts on column 12, but all commands should start at the beginning of the line.` | 2,653 |

## Human inspection sample

The companion sample report contains one deterministic token-prefix and one completion record from each mathematical area. The selection is hash-based, so rerunning the audit on unchanged data selects the same records.
