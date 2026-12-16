# ReProver compatibility pilot

This is an analysis-only test. None of these proposals or Lean responses are automatically added to the training dataset.

## Setup

- Checkpoints: **1** from **1** training-set proofs.
- Proposals checked: **5**.
- Model: `kaiyuy/leandojo-lean4-tacgen-byt5-small`.
- Model revision: `main`.
- Lean: `leanprover/lean4:v4.33.1`.
- Mathlib: `0df444a360eaa60ab8c11dca51a86af692955474`.
- Generation: deterministic beam search.

## Outcomes

| Outcome | Attempts | Share |
|---|---:|---:|
| `recognized_tactic_failure` | 1 | 20.0% |
| `unknown_name_or_tactic` | 4 | 80.0% |
| Duplicate suggestion within one checkpoint | 0 | 0.0% |

No automatic pass/fail threshold is applied. The intended decision is whether most outputs are recognizable current Lean and whether rejected tactics are varied rather than dominated by syntax or obsolete names.

## Checkpoint balance

- Areas: {"nat": 1}
- Proof positions: {"late": 1}

## Exact examples

### `recognized_tactic_failure`

#### centralBinom_lt_four_pow — candidate 4

Area: `nat`; proof position: `late`.

Input proof state:

```lean
n : ℕ
h : n ≠ 0
⊢ n.centralBinom < 2 ^ (2 * n)
```

ReProver proposal:

```lean
rw [centralBinom, Nat.succ_le_iff]
```

Lean goals after the proposal:

```text
n : ℕ
h : n ≠ 0
⊢ (2 * n).choose n < 2 ^ (2 * n)
```

Lean diagnostics:

```text
[error] Tactic `rewrite` failed: Did not find an occurrence of the pattern
  succ ?m.0 ≤ ?m.1
in the target expression
  (2 * n).choose n < 2 ^ (2 * n)

n : ℕ
h : n ≠ 0
⊢ (2 * n).choose n < 2 ^ (2 * n)
```

### `unknown_name_or_tactic`

#### centralBinom_lt_four_pow — candidate 1

Area: `nat`; proof position: `late`.

Input proof state:

```lean
n : ℕ
h : n ≠ 0
⊢ n.centralBinom < 2 ^ (2 * n)
```

ReProver proposal:

```lean
rw [centralBinom_def_pos h]
```

Lean goals after the proposal:

```text
n : ℕ
h : n ≠ 0
⊢ n.centralBinom < 2 ^ (2 * n)
```

Lean diagnostics:

```text
[error] unsolved goals
n : ℕ
h : n ≠ 0
⊢ n.centralBinom < 2 ^ (2 * n)

[error] Unknown identifier `centralBinom_def_pos`
```
#### centralBinom_lt_four_pow — candidate 2

Area: `nat`; proof position: `late`.

Input proof state:

```lean
n : ℕ
h : n ≠ 0
⊢ n.centralBinom < 2 ^ (2 * n)
```

ReProver proposal:

```lean
apply lt_of_le_of_lt (centralBinom_le n)
```

Lean goals after the proposal:

```text
n : ℕ
h : n ≠ 0
⊢ ?m.0 < 2 ^ (2 * n)

n : ℕ
h : n ≠ 0
⊢ ℕ
```

Lean diagnostics:

```text
[error] unsolved goals
n : ℕ
h : n ≠ 0
⊢ ?m.0 < 2 ^ (2 * n)

n : ℕ
h : n ≠ 0
⊢ ℕ

[error] Unknown identifier `centralBinom_le`
```
#### centralBinom_lt_four_pow — candidate 3

Area: `nat`; proof position: `late`.

Input proof state:

```lean
n : ℕ
h : n ≠ 0
⊢ n.centralBinom < 2 ^ (2 * n)
```

ReProver proposal:

```lean
apply lt_of_le_of_lt (centralBinom_le _)
```

Lean goals after the proposal:

```text
n : ℕ
h : n ≠ 0
⊢ ?m.0 < 2 ^ (2 * n)

n : ℕ
h : n ≠ 0
⊢ ℕ
```

Lean diagnostics:

```text
[error] unsolved goals
n : ℕ
h : n ≠ 0
⊢ ?m.0 < 2 ^ (2 * n)

n : ℕ
h : n ≠ 0
⊢ ℕ

[error] Unknown identifier `centralBinom_le`
```
