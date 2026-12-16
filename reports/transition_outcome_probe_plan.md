# Four-way transition-outcome probe plan

The frozen base and SFT models receive only the attempted Lean code. A linear classifier at each layer predicts Lean's verified outcome.

| Split | Transitions | Proofs | Error | Unchanged | Changed/open | Closed |
|---|---:|---:|---:|---:|---:|---:|
| Train | 16,690 | 3,338 | 9,655 | 89 | 5,870 | 1,076 |
| Validation | 1,985 | 397 | 1,195 | 15 | 658 | 117 |
| Test | 1,940 | 388 | 1,127 | 6 | 662 | 145 |

The natural proof-level split is preserved. Class-weighted training uses every example; no class is duplicated or discarded.

## Known limitation

Only **6** test transitions are unchanged. Its per-class recall is therefore descriptive and unstable, not a precise estimate.
