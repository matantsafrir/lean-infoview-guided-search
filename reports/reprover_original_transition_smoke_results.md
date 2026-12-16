# Clean ReProver transition pilot

Each location was frozen from an original completed Mathlib proof before ReProver generated tactics. Lean evaluated the before-state and attempted after-state incrementally through the same extraction path.

- Checkpoints: 200
- Proposals: 1,000
- System errors: 0

| Split | Error | Unchanged | Changed/open | Closed |
|---|---:|---:|---:|---:|
| train | 443 | 4 | 307 | 46 |
| validation | 59 | 3 | 37 | 1 |
| test | 62 | 0 | 29 | 9 |

## Overall labels

- `error`: 564
- `unchanged`: 7
- `changed_open`: 373
- `closed`: 56

The natural label distribution is preserved in these results. A later probe plan may create a balanced training view without changing the natural test distribution.
