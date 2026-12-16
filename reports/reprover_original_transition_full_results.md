# Clean ReProver transition pilot

Each location was frozen from an original completed Mathlib proof before ReProver generated tactics. Lean evaluated the before-state and attempted after-state incrementally through the same extraction path.

- Checkpoints: 4,123
- Proposals: 20,615
- System errors: 0

| Split | Error | Unchanged | Changed/open | Closed |
|---|---:|---:|---:|---:|
| train | 9,655 | 89 | 5,870 | 1,076 |
| validation | 1,195 | 15 | 658 | 117 |
| test | 1,127 | 6 | 662 | 145 |

## Overall labels

- `error`: 11,977
- `unchanged`: 110
- `changed_open`: 7,190
- `closed`: 1,338

The natural label distribution is preserved in these results. A later probe plan may create a balanced training view without changing the natural test distribution.
