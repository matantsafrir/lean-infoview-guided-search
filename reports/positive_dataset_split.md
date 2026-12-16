# Positive dataset theorem-level split

Every original theorem or lemma is assigned to exactly one split. All of its current prefixes, its completion record, and any future generated variants must inherit this assignment.

## Method

- Unit: **parent theorem or lemma**.
- Seed: `lean-infoview-mathlib-positive-v1`.
- Assignment: order parent IDs by a seeded SHA-256 rank, then allocate exact 80%/10%/10% proof counts.
- No mathematical families or theorem names were manually assigned.

## Coverage

- 9,511 proofs and 151,456 records assigned.
- Cross-split parent overlap: 0.

| Split | Proofs | Proof share | Records | Record share | Prefixes | Completions |
|---|---:|---:|---:|---:|---:|---:|
| train | 7,609 | 80.0% | 123,255 | 81.4% | 115,646 | 7,609 |
| validation | 951 | 10.0% | 13,721 | 9.1% | 12,770 | 951 |
| test | 951 | 10.0% | 14,480 | 9.6% | 13,529 | 951 |

## Proof counts by mathematical area

| Area | Train | Validation | Test | Total |
|---|---:|---:|---:|---:|
| bool | 68 | 10 | 7 | 85 |
| finite | 44 | 6 | 3 | 53 |
| finset | 1,326 | 188 | 207 | 1,721 |
| fintype | 336 | 33 | 41 | 410 |
| int | 329 | 48 | 27 | 404 |
| interval | 1,054 | 115 | 129 | 1,298 |
| logic | 1,362 | 168 | 148 | 1,678 |
| nat | 1,193 | 134 | 133 | 1,460 |
| set | 1,897 | 249 | 256 | 2,402 |

Record shares need not be exactly 80/10/10 because proofs have different numbers of prefixes. The split is intentionally performed at the proof level, which is the unit required to prevent leakage.
