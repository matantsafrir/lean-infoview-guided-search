# Original-proof ReProver transition smoke test

The locations come from completed Mathlib proofs, not from a ReProver search trajectory. One location was chosen per proof before ReProver generated any candidate tactic.

- Selected original proof locations: 4,123
- Eligible `by` proofs: 4,123
- Eligible complete-tactic boundaries: 8,253
- Selected immediately after `by`: 3,146
- Selected later in the original proof: 977

| Split | Selected proofs |
|---|---:|
| train | 3,338 |
| validation | 397 |
| test | 388 |

Every selected state has active goals and was accepted by Lean as a complete prefix. Non-initial locations must also end before the next original proof line, which conservatively avoids stopping inside a multi-token tactic.

The next stage asks ReProver for five tactics per location, removes exact duplicates, and has Lean evaluate every retained transition.
