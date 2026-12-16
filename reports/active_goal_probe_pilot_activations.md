# Active-goal probe pilot activation validation

The base and SFT models processed the same frozen Lean inputs. Each saved row contains the final-prompt-token representation from the embedding and every transformer layer.

| Split | Examples per model | Representations | Hidden size |
|---|---:|---:|---:|
| validation | 2,000 | 37 | 2,048 |
| test | 2,000 | 37 | 2,048 |

## Integrity checks

- Every extraction complete: **True**
- Base/SFT example order identical: **True**
- Base/SFT labels identical: **True**
- Base/SFT input hashes identical: **True**
- Representation shapes compatible: **True**
