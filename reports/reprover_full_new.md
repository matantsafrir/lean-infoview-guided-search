# ReProver compatibility pilot

This is an analysis-only test. None of these proposals or Lean responses are automatically added to the training dataset.

## Setup

- Checkpoints: **7,588** from **4,365** training-set proofs.
- Proposals checked: **37,940**.
- Model: `kaiyuy/leandojo-lean4-tacgen-byt5-small`.
- Model revision: `main`.
- Lean: `leanprover/lean4:v4.33.1`.
- Mathlib: `0df444a360eaa60ab8c11dca51a86af692955474`.
- Generation: deterministic beam search.

## Outcomes

| Outcome | Attempts | Share |
|---|---:|---:|
| `accepted_closed_goal` | 2,113 | 5.6% |
| `accepted_with_open_goals` | 10,834 | 28.6% |
| `invalid_syntax` | 5,635 | 14.9% |
| `recognized_tactic_failure` | 11,331 | 29.9% |
| `unknown_name_or_tactic` | 8,027 | 21.2% |
| Duplicate suggestion within one checkpoint | 0 | 0.0% |

No automatic pass/fail threshold is applied. The intended decision is whether most outputs are recognizable current Lean and whether rejected tactics are varied rather than dominated by syntax or obsolete names.

## Checkpoint balance

- Areas: {"bool": 28, "finite": 19, "finset": 1472, "fintype": 317, "int": 391, "interval": 883, "logic": 790, "nat": 2136, "set": 1552}
- Proof positions: {"late": 1870, "middle": 2095, "start": 3623}

## Exact examples

### `accepted_closed_goal`

#### Ioi_nonempty — candidate 3

Area: `interval`; proof position: `start`.

Input proof state:

```lean
α : Type u_2
a : α
inst✝¹ : Preorder α
inst✝ : LocallyFiniteOrderTop α
⊢ (Ioi a).Nonempty ↔ ¬IsMax a
```

ReProver proposal:

```lean
simp [Finset.Nonempty]
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[information] Goals accomplished!
```
#### image₂_nonempty_iff — candidate 2

Area: `finset`; proof position: `start`.

Input proof state:

```lean
α : Type u_1
β : Type u_3
γ : Type u_5
inst✝ : DecidableEq γ
f : α → β → γ
s : Finset α
t : Finset β
⊢ (image₂ f s t).Nonempty ↔ s.Nonempty ∧ t.Nonempty
```

ReProver proposal:

```lean
simp [Finset.Nonempty]
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[information] Goals accomplished!
```
#### image₂_nonempty_iff — candidate 4

Area: `finset`; proof position: `start`.

Input proof state:

```lean
α : Type u_1
β : Type u_3
γ : Type u_5
inst✝ : DecidableEq γ
f : α → β → γ
s : Finset α
t : Finset β
⊢ (image₂ f s t).Nonempty ↔ s.Nonempty ∧ t.Nonempty
```

ReProver proposal:

```lean
simp [Finset.Nonempty, image₂_nonempty_iff]
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[information] Goals accomplished!

[warning] This simp argument is unused:
  image₂_nonempty_iff

Hint: Omit it from the simp argument list.
  [apply] simp [Finset.Nonempty]

Note: This linter can be disabled with `set_option linter.unusedSimpArgs false`
```

### `accepted_with_open_goals`

#### Fin.univ_image_getElem' — candidate 1

Area: `fintype`; proof position: `start`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
⊢ image (fun i ↦ f l[↑i]) univ = (List.map f l).toFinset
```

ReProver proposal:

```lean
ext
```

Lean goals after the proposal:

```text
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
a✝ : β
⊢ a✝ ∈ image (fun i => f l[↑i]) univ ↔ a✝ ∈ (List.map f l).toFinset
```

Lean diagnostics:

```text
[error] unsolved goals
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
a✝ : β
⊢ a✝ ∈ image (fun i => f l[↑i]) univ ↔ a✝ ∈ (List.map f l).toFinset
```
#### Fin.univ_image_getElem' — candidate 3

Area: `fintype`; proof position: `start`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
⊢ image (fun i ↦ f l[↑i]) univ = (List.map f l).toFinset
```

ReProver proposal:

```lean
ext x
```

Lean goals after the proposal:

```text
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
x : β
⊢ x ∈ image (fun i => f l[↑i]) univ ↔ x ∈ (List.map f l).toFinset
```

Lean diagnostics:

```text
[error] unsolved goals
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
x : β
⊢ x ∈ image (fun i => f l[↑i]) univ ↔ x ∈ (List.map f l).toFinset
```
#### image_inter — candidate 1

Area: `set`; proof position: `middle`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
a✝ : β
⊢ a✝ ∈ f' ⁻¹' s₁ ∩ f '' s → a✝ ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

ReProver proposal:

```lean
simp
```

Lean goals after the proposal:

```text
α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
a✝ : β
simp : a✝ ∈ f' ⁻¹' s₁ ∩ f '' s
⊢ a✝ ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

Lean diagnostics:

```text
[error] unsolved goals
α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
a✝ : β
simp : a✝ ∈ f' ⁻¹' s₁ ∩ f '' s
⊢ a✝ ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

### `invalid_syntax`

#### mem_fixedLengthDigits_iff — candidate 5

Area: `nat`; proof position: `start`.

Input proof state:

```lean
b : ℕ
hb : 1 < b
l : ℕ
L : List ℕ
⊢ L ∈ fixedLengthDigits hb l ↔ L.length = l ∧ ∀ x ∈ L, x < b
```

ReProver proposal:

```lean
simp only [fixedLengthDigits, List.mem_map, List.mem_fixedLength, List.length_eq_zero,
  List.length_eq_zero, List.length_eq_zer
```

Lean goals after the proposal:

```text
b : ℕ
hb : 1 < b
l : ℕ
L : List ℕ
⊢ L ∈ {L | L.length = l ∧ ∀ x ∈ L, x < b}.toFinset ↔ L.length = l ∧ ∀ x ∈ L, x < b
```

Lean diagnostics:

```text
[error] unsolved goals
b : ℕ
hb : 1 < b
l : ℕ
L : List ℕ
⊢ L ∈ {L | L.length = l ∧ ∀ x ∈ L, x < b}.toFinset ↔ L.length = l ∧ ∀ x ∈ L, x < b

[error] Unknown constant `List.mem_fixedLength`

[error] Unknown constant `List.length_eq_zero`

[error] Unknown constant `List.length_eq_zero`

[error] Unknown constant `List.length_eq_zer`

[error] unexpected end of input; expected ']'
```
#### image_inter — candidate 1

Area: `set`; proof position: `late`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
x : α
hx : x ∈ s
h₁ : f x ∈ f' ⁻¹' s₁
⊢ f x ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

ReProver proposal:

```lean
rw [mem_inter_iff]
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[error] Tactic `introN` failed: There are no additional binders or `let` bindings in the goal to introduce

α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
x : α
hx : x ∈ s
h₁ : f x ∈ f' ⁻¹' s₁
⊢ f x ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s

[error] unexpected token '['; expected command
```
#### image_inter — candidate 2

Area: `set`; proof position: `late`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
x : α
hx : x ∈ s
h₁ : f x ∈ f' ⁻¹' s₁
⊢ f x ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

ReProver proposal:

```lean
rw [mem_inter_iff] at h₁
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[error] Tactic `introN` failed: There are no additional binders or `let` bindings in the goal to introduce

α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
x : α
hx : x ∈ s
h₁ : f x ∈ f' ⁻¹' s₁
⊢ f x ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s

[error] unexpected token '['; expected command
```

### `recognized_tactic_failure`

#### Fin.univ_image_getElem' — candidate 2

Area: `fintype`; proof position: `start`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
⊢ image (fun i ↦ f l[↑i]) univ = (List.map f l).toFinset
```

ReProver proposal:

```lean
simp
```

Lean goals after the proposal:

```text
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
⊢ image (fun i => f l[↑i]) univ = (List.map f l).toFinset
```

Lean diagnostics:

```text
[error] `simp` made no progress
```
#### image_inter — candidate 4

Area: `set`; proof position: `middle`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
a✝ : β
⊢ a✝ ∈ f' ⁻¹' s₁ ∩ f '' s → a✝ ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

ReProver proposal:

```lean
rintro ⟨⟨a, ha, rfl⟩, ha'⟩
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[error] Tactic `introN` failed: There are no additional binders or `let` bindings in the goal to introduce

α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
a✝ : β
rintro : a✝ ∈ f' ⁻¹' s₁ ∩ f '' s
⊢ a✝ ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```
#### image_inter — candidate 2

Area: `set`; proof position: `late`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
x : α
hx : x ∈ s
h₁ : f x ∈ f' ⁻¹' s₁
⊢ f x ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

ReProver proposal:

```lean
rw [mem_inter_iff] at h₁
```

Lean goals after the proposal:

```text
α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
x : α
hx : x ∈ s
h₁ : f x ∈ f' ⁻¹' s₁
⊢ f x ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

Lean diagnostics:

```text
[error] Tactic `rewrite` failed: Did not find an occurrence of the pattern
  ?x ∈ ?a ∩ ?b
in the target expression
  f x ∈ f' ⁻¹' s₁

α : Type u_1
β : Type u_2
s s₁ : Set α
f : α → β
f' : β → α
hf : LeftInvOn f' f s
x : α
hx : x ∈ s
h₁ : f x ∈ f' ⁻¹' s₁
⊢ f x ∈ f' ⁻¹' (s₁ ∩ s) ∩ f '' s
```

### `unknown_name_or_tactic`

#### Fin.univ_image_getElem' — candidate 4

Area: `fintype`; proof position: `start`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
⊢ image (fun i ↦ f l[↑i]) univ = (List.map f l).toFinset
```

ReProver proposal:

```lean
induction' l with _ l_ih
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[error] unsolved goals
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
⊢ image (fun i => f l[↑i]) univ = (List.map f l).toFinset

[error] unknown tactic
```
#### Fin.univ_image_getElem' — candidate 5

Area: `fintype`; proof position: `start`.

Input proof state:

```lean
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
⊢ image (fun i ↦ f l[↑i]) univ = (List.map f l).toFinset
```

ReProver proposal:

```lean
induction' l with i l ih
```

Lean goals after the proposal:

```text
<NO_GOALS>
```

Lean diagnostics:

```text
[error] unsolved goals
α : Type u_1
β : Type u_2
inst✝ : DecidableEq β
l : List α
f : α → β
⊢ image (fun i => f l[↑i]) univ = (List.map f l).toFinset

[error] unknown tactic
```
#### mem_fixedLengthDigits_iff — candidate 1

Area: `nat`; proof position: `start`.

Input proof state:

```lean
b : ℕ
hb : 1 < b
l : ℕ
L : List ℕ
⊢ L ∈ fixedLengthDigits hb l ↔ L.length = l ∧ ∀ x ∈ L, x < b
```

ReProver proposal:

```lean
simp only [fixedLengthDigits, List.mem_map, List.mem_fixedLengthDigits]
```

Lean goals after the proposal:

```text
b : ℕ
hb : 1 < b
l : ℕ
L : List ℕ
⊢ L ∈ {L | L.length = l ∧ ∀ x ∈ L, x < b}.toFinset ↔ L.length = l ∧ ∀ x ∈ L, x < b
```

Lean diagnostics:

```text
[error] unsolved goals
b : ℕ
hb : 1 < b
l : ℕ
L : List ℕ
⊢ L ∈ {L | L.length = l ∧ ∀ x ∈ L, x < b}.toFinset ↔ L.length = l ∧ ∀ x ∈ L, x < b

[warning] This simp argument is unused:
  List.mem_map

Hint: Omit it from the simp argument list.
  [apply] simp only [fixedLengthDigits, List.mem_fixedLengthDigits]

Note: This linter can be disabled with `set_option linter.unusedSimpArgs false`

[error] Unknown constant `List.mem_fixedLengthDigits`
```
