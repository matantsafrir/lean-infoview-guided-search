# Classifier-guided ReProver search

Both searches start from the same theorem statements, use the same ReProver model and five-candidate setting, and receive the same maximum number of logical Lean calls. The guided condition only changes tactic order; no candidate is discarded.

- Theorems: 388
- Split: `test`
- Candidates per state: 5
- Maximum Lean calls per theorem: 50
- Validation-selected classifier representation: `transformer_layer_29`
- Physical Lean evaluations performed: 10,203

| Lean-call limit | Ordinary solved | Guided solved | Difference |
|---:|---:|---:|---:|
| 5 | 68 | 85 | +17 |
| 10 | 82 | 93 | +11 |
| 25 | 100 | 103 | +3 |
| 50 | 106 | 105 | -1 |

## Maximum-budget results

- Ordinary: 106/388 solved (27.3%); 7,311 logical Lean calls
- Guided: 105/388 solved (27.1%); 7,053 logical Lean calls

## Paired theorem outcomes

- Both solved: 103
- Ordinary only: 3
- Guided only: 2
- Neither solved: 280
- Median Lean calls saved on jointly solved theorems: 0

The primary cost is logical Lean calls. Physical duplicate checks shared by both policies may be executed once for computational efficiency, while each policy is charged independently.
