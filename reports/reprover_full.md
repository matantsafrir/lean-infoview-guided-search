# ReProver compatibility pilot

This is an analysis-only test. None of these proposals or Lean responses are automatically added to the training dataset.

## Setup

- Checkpoints: **8,588** from **4,601** training-set proofs.
- Proposals checked: **42,940**.
- Model: `kaiyuy/leandojo-lean4-tacgen-byt5-small`.
- Model revision: `main`.
- Lean: `leanprover/lean4:v4.33.1`.
- Mathlib: `0df444a360eaa60ab8c11dca51a86af692955474`.
- Generation: deterministic beam search.

## Outcomes

| Outcome | Attempts | Share |
|---|---:|---:|
| `accepted_closed_goal` | 2,568 | 6.0% |
| `accepted_with_open_goals` | 12,483 | 29.1% |
| `invalid_syntax` | 5,689 | 13.2% |
| `recognized_tactic_failure` | 12,963 | 30.2% |
| `unknown_name_or_tactic` | 9,237 | 21.5% |
| Duplicate suggestion within one checkpoint | 0 | 0.0% |

No automatic pass/fail threshold is applied. The intended decision is whether most outputs are recognizable current Lean and whether rejected tactics are varied rather than dominated by syntax or obsolete names.

## Checkpoint balance

- Areas: {"bool": 81, "finite": 29, "finset": 1614, "fintype": 427, "int": 512, "interval": 1024, "logic": 931, "nat": 2277, "set": 1693}
- Proof positions: {"late": 2181, "middle": 2402, "start": 4005}

## Exact examples

### `accepted_closed_goal`

#### not_iff_not — candidate 1

Area: `bool`; proof position: `start`.

Input proof state:

```lean
⊢ ∀ {b : Bool}, (!b) = true ↔ ¬b = true
```

ReProver proposal:

```lean
decide
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[information] Goals accomplished!
```
#### not_iff_not — candidate 2

Area: `bool`; proof position: `start`.

Input proof state:

```lean
⊢ ∀ {b : Bool}, (!b) = true ↔ ¬b = true
```

ReProver proposal:

```lean
simp
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[information] Goals accomplished!
```
#### infinite_sum — candidate 1

Area: `fintype`; proof position: `late`.

Input proof state:

```lean
case intro
α : Type u_1
β : Type u_2
left✝ : Finite α
right✝ : Finite β
⊢ Finite (α ⊕ β)
```

ReProver proposal:

```lean
infer_instance
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[information] Goals accomplished!
```

### `accepted_with_open_goals`

#### length_div_two_le_count_bool — candidate 1

Area: `bool`; proof position: `late`.

Input proof state:

```lean
l : List Bool
hl : IsChain (fun x1 x2 ↦ x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ 2 * count b l
```

ReProver proposal:

```lean
simp
```

Lean goals after the proposal:

```text
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length ≤ 2 * count b l + 1
```

Lean diagnostics:

```text
[error] unsolved goals
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length ≤ 2 * count b l + 1
```
#### length_div_two_le_count_bool — candidate 2

Area: `bool`; proof position: `late`.

Input proof state:

```lean
l : List Bool
hl : IsChain (fun x1 x2 ↦ x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ 2 * count b l
```

ReProver proposal:

```lean
rw [two_mul]
```

Lean goals after the proposal:

```text
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
```

Lean diagnostics:

```text
[error] unsolved goals
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
```
#### not_iff_not — candidate 3

Area: `bool`; proof position: `start`.

Input proof state:

```lean
⊢ ∀ {b : Bool}, (!b) = true ↔ ¬b = true
```

ReProver proposal:

```lean
intros
```

Lean goals after the proposal:

```text
b✝ : Bool
⊢ (!b✝) = true ↔ ¬b✝ = true
```

Lean diagnostics:

```text
[error] unsolved goals
b✝ : Bool
⊢ (!b✝) = true ↔ ¬b✝ = true
```

### `invalid_syntax`

#### card_eq_of_bijective — candidate 4

Area: `finset`; proof position: `middle`.

Input proof state:

```lean
case mp
α : Type u_1
s : Finset α
n : ℕ
f : (i : ℕ) → i < n → α
hf : ∀ a ∈ s, ∃ i, ∃ (h : i < n), f i h = a
hf' : ∀ (i : ℕ) (h : i < n), f i h ∈ s
f_inj : ∀ (i j : ℕ) (hi : i < n) (hj : j < n), f i hi = f j hj → i = j
a : α
⊢ a ∈ s → ∃ i, ∃ (hi : i ∈ range n), f i ⋯ = a

case mpr
α : Type u_1
s : Finset α
n : ℕ
f : (i : ℕ) → i < n → α
hf : ∀ a ∈ s, ∃ i, ∃ (h : i < n), f i h = a
hf' : ∀ (i : ℕ) (h : i < n), f i h ∈ s
f_inj : ∀ (i j : ℕ) (hi : i < n) (hj : j < n), f i hi = f j hj → i = j
a : α
⊢ (∃ i, ∃ (hi : i ∈ range n), f i ⋯ = a) → a ∈ s
```

ReProver proposal:

```lean
exacts [fun ⟨i, hi⟩ => ⟨i, mem_range_self _, rfl⟩, fun ⟨i, hi⟩ => ⟨i, hi⟩⟩
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[error] unsolved goals
α : Type u_1
s : Finset α
n : ℕ
f : (i : ℕ) → i < n → α
hf : ∀ a ∈ s, ∃ i, ∃ (h : i < n), f i h = a
hf' : ∀ (i : ℕ) (h : i < n), f i h ∈ s
f_inj : ∀ (i j : ℕ) (hi : i < n) (hj : j < n), f i hi = f j hj → i = j
this : s = image (fun i => f ↑i ⋯) (range n).attach
⊢ #s = n

[error] Invalid `⟨...⟩` notation: The expected type
  Quot.lift (fun l => a ∈ l) ⋯ s.val
is not an inductive type

Note: This notation can only be used when the expected type is an inductive type with a single constructor

[error] Invalid `⟨...⟩` notation: The expected type
  Quot.lift (fun l => a ∈ l) ⋯ s.val
is not an inductive type

Note: This notation can only be used when the expected type is an inductive type with a single constructor

[error] unexpected token '⟩'; expected ']'
```
#### bodd_mul — candidate 5

Area: `int`; proof position: `start`.

Input proof state:

```lean
m n : ℤ
⊢ (m * n).bodd = (m.bodd && n.bodd)
```

ReProver proposal:

```lean
induction m generalizing m generalizing m generalizing m n
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[error] Variable `m` cannot be generalized because the induction target depends on it

[error] unexpected token 'generalizing'; expected command
```
#### Ico_filter_coprime_le — candidate 2

Area: `nat`; proof position: `late`.

Input proof state:

```lean
a k n : ℕ
a_ne_zero : a ≠ 0
i : ℕ
ih : #({x ∈ Ico k (k + n % a + a * i) | a.Coprime x}) ≤ φ a * (i + 1)
⊢ #({x ∈ Ico k (k + n % a + a * i) | a.Coprime x} ∪ {x ∈ Ico (k + n % a + a * i) (k + n % a + a * i + a) | a.Coprime x}) ≤
  #({x ∈ Ico k (k + n % a + a * i) | a.Coprime x}) +
    #({x ∈ Ico (k + n % a + a * i) (k + n % a + a * i + a) | a.Coprime x})
```

ReProver proposal:

```lean
refine le_trans (mk_union_le _ _)?_
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[error] unsolved goals
case succ.calc.step
a k n : ℕ
a_ne_zero : a ≠ 0
i : ℕ
ih : #({x ∈ Ico k (k + n % a + a * i) | a.Coprime x}) ≤ φ a * (i + 1)
⊢ #({x ∈ Ico k (k + n % a + a * i) | a.Coprime x}) + φ a ≤ φ a * i + φ a + φ a

[error] Unknown identifier `mk_union_le`

[error] unexpected token '?'; expected 'binder_predicate'
```

### `recognized_tactic_failure`

#### length_div_two_le_count_bool — candidate 3

Area: `bool`; proof position: `late`.

Input proof state:

```lean
l : List Bool
hl : IsChain (fun x1 x2 ↦ x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ 2 * count b l
```

ReProver proposal:

```lean
rw [two_mul, two_mul]
```

Lean goals after the proposal:

```text
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
```

Lean diagnostics:

```text
[error] Tactic `rewrite` failed: Did not find an occurrence of the pattern
  2 * ?n
in the target expression
  l.length - (2 - 1) ≤ count b l + count b l

l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
```
#### ofNat_le_ofNat — candidate 1

Area: `bool`; proof position: `middle`.

Input proof state:

```lean
n m : Nat
h : n ≤ m
⊢ (!decide (n = 0)) ≤ !decide (m = 0)
```

ReProver proposal:

```lean
simp
```

Lean goals after the proposal:

```text
n m : Nat
h : n ≤ m
⊢ (!decide (n = 0)) ≤ !decide (m = 0)
```

Lean diagnostics:

```text
[error] `simp` made no progress
```
#### ofNat_le_ofNat — candidate 2

Area: `bool`; proof position: `middle`.

Input proof state:

```lean
n m : Nat
h : n ≤ m
⊢ (!decide (n = 0)) ≤ !decide (m = 0)
```

ReProver proposal:

```lean
simp [h]
```

Lean goals after the proposal:

```text
n m : Nat
h : n ≤ m
⊢ (!decide (n = 0)) ≤ !decide (m = 0)
```

Lean diagnostics:

```text
[error] `simp` made no progress
```

### `unknown_name_or_tactic`

#### length_div_two_le_count_bool — candidate 4

Area: `bool`; proof position: `late`.

Input proof state:

```lean
l : List Bool
hl : IsChain (fun x1 x2 ↦ x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ 2 * count b l
```

ReProver proposal:

```lean
rw [two_mul, count_self hl]
```

Lean goals after the proposal:

```text
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
```

Lean diagnostics:

```text
[error] unsolved goals
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l

[error] Unknown identifier `count_self`
```
#### length_div_two_le_count_bool — candidate 5

Area: `bool`; proof position: `late`.

Input proof state:

```lean
l : List Bool
hl : IsChain (fun x1 x2 ↦ x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ 2 * count b l
```

ReProver proposal:

```lean
rw [two_mul, two_mul_count_length_succ]
```

Lean goals after the proposal:

```text
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
```

Lean diagnostics:

```text
[error] unsolved goals
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l

[error] Unknown identifier `two_mul_count_length_succ`
```
#### ofNat_le_ofNat — candidate 4

Area: `bool`; proof position: `middle`.

Input proof state:

```lean
n m : Nat
h : n ≤ m
⊢ (!decide (n = 0)) ≤ !decide (m = 0)
```

ReProver proposal:

```lean
simp [decide_le_true]
```

Lean goals after the proposal:

```text
n m : Nat
h : n ≤ m
⊢ (!decide (n = 0)) ≤ !decide (m = 0)
```

Lean diagnostics:

```text
[error] `simp` made no progress

[error] Unknown identifier `decide_le_true`
```
