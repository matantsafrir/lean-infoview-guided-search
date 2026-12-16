# Classifier-guided ReProver search

All searches start from the same theorem statements, use the same ReProver model and five-candidate setting, and receive the same maximum number of logical Lean calls. The guided condition changes tactic order.

- Theorems: 388
- Split: `test`
- Candidates per state: 5
- Maximum Lean calls per theorem: 50
- Validation-selected classifier representation: `transformer_layer_29`
- Physical Lean evaluations performed: 11,285
- Pruning rule: backtrack without a logical Lean call when all five candidates are predicted as `error` or `unchanged`
- Audit-only physical evaluations: 950

| Lean-call limit | Ordinary solved | Reorder-only solved | Reorder + prune solved | Prune - ordinary |
|---:|---:|---:|---:|---:|
| 5 | 68 | 85 | 83 | +15 |
| 10 | 82 | 93 | 91 | +9 |
| 25 | 100 | 103 | 100 | +0 |
| 50 | 106 | 105 | 102 | -4 |

## Maximum-budget results

- Ordinary: 106/388 solved (27.3%); 7,311 logical Lean calls
- Reorder-only: 105/388 solved (27.1%); 7,053 logical Lean calls
- Reorder + prune: 102/388 solved (26.3%); 6,150 logical Lean calls

## Paired theorem outcomes

### Ordinary vs. Reorder-only

- Both solved: 103
- Ordinary only: 3
- Reorder-only only: 2
- Neither solved: 280
- Median Lean calls saved on jointly solved theorems: 0

### Ordinary vs. Reorder + prune

- Both solved: 100
- Ordinary only: 6
- Reorder + prune only: 2
- Neither solved: 280
- Median Lean calls saved on jointly solved theorems: 0.0

## Unanimous-bad pruning audit

- Nodes pruned: 190
- Theorems with at least one pruned node: 146
- Safe prunes (no candidate actually changed or closed the state): 128
- Unsafe prunes: 62
- Safe-prune rate: 67.4%
- Actual candidate outcomes: {'changed_open': 77, 'closed': 2, 'error': 871}

Audit-only Lean checks reveal whether pruning decisions were correct but are not charged to the simulated pruning policy.

The primary cost is logical Lean calls. Physical duplicate and audit checks may be executed once for computational efficiency, while each simulated policy is charged independently.
