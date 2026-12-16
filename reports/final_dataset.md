# Final combined dataset

The model-facing files contain exactly two string fields: `input` and `target`. All identifiers, split assignments, provenance, and analysis labels are stored only in separate index files.

## Counts

- Total: **192,174** examples.
- Positive: **151,427**.
- ReProver: **40,747**.
- Long positive exclusions: **29**.
- ReProver inputs already present among positive examples: **2,193**.

| Split | Positive | ReProver | Total |
|---|---:|---:|---:|
| train | 123,232 | 32,881 | 156,113 |
| validation | 13,718 | 3,831 | 17,549 |
| test | 14,477 | 4,035 | 18,512 |

## Integrity

- Quality gate: **passed**.
- Conflicting repeated inputs: **0**.
- Inputs repeated across splits: **0**.
- Parent overlap across splits: **0**.
- Exact duplicate pairs beyond the first: **0**.

## Model-facing previews

### Original unfinished proof

Input:

```lean
module

public import Mathlib.Init

public section

variable {α : Type*} {p : α → Prop} [DecidablePred p] {l : List α} {a : α}

namespace List

theorem all_iff_forall_prop : (all l fun a => p a) ↔ ∀ a ∈ l, p a := by
```

Target:

```text
<GOALS>
<GOAL>
α : Type u_1
p : α → Prop
inst✝ : DecidablePred p
l : List α
⊢ (l.all fun a ↦ decide (p a)) = true ↔ ∀ (a : α), a ∈ l → p a
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
α : Type u_1
p : α → Prop
inst✝ : DecidablePred p
l : List α
⊢ (l.all fun a ↦ decide (p a)) = true ↔ ∀ (a : α), a ∈ l → p a
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### Original completed proof

Input:

```lean
module

public import Mathlib.Init

public section

variable {α : Type*} {p : α → Prop} [DecidablePred p] {l : List α} {a : α}

namespace List

theorem all_iff_forall_prop : (all l fun a => p a) ↔ ∀ a ∈ l, p a := by
  simp

```

Target:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### Accepted ReProver suggestion

Input:

```lean
module

public import Mathlib.Algebra.Order.Group.Nat
public import Mathlib.Algebra.Order.Monoid.NatCast
public import Mathlib.Algebra.Ring.Parity
public import Mathlib.Data.List.Chain

public section

namespace List

namespace IsChain

variable {l : List Bool}

theorem length_div_two_le_count_bool (hl : IsChain (· ≠ ·) l) (b : Bool) :
    length l / 2 ≤ count b l := by
  rw [Nat.div_le_iff_le_mul_add_pred two_pos, ← tsub_le_iff_right]
  simp
```

Target:

```text
<GOALS>
<GOAL>
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length ≤ 2 * count b l + 1
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length ≤ 2 * count b l + 1
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### Recognized tactic failure

Input:

```lean
module

public import Mathlib.Algebra.Order.Group.Nat
public import Mathlib.Algebra.Order.Monoid.NatCast
public import Mathlib.Algebra.Ring.Parity
public import Mathlib.Data.List.Chain

public section

namespace List

namespace IsChain

variable {l : List Bool}

theorem length_div_two_le_count_bool (hl : IsChain (· ≠ ·) l) (b : Bool) :
    length l / 2 ≤ count b l := by
  rw [Nat.div_le_iff_le_mul_add_pred two_pos, ← tsub_le_iff_right]
  rw [two_mul, two_mul]
```

Target:

```text
<GOALS>
<GOAL>
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `rewrite` failed: Did not find an occurrence of the pattern
  2 * ?n
in the target expression
  l.length - (2 - 1) ≤ count b l + count b l

l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### Syntax error

Input:

```lean
module

public import Mathlib.Data.Finset.Basic
public import Mathlib.Data.Finset.Image
public import Mathlib.Data.Finset.Lattice.Lemmas

@[expose] public section

open Function Multiset Nat

variable {α β R : Type*}

open scoped Finset

namespace Finset

variable {s t u : Finset α} {f : α → β} {n : ℕ}

section bij

/--
See also `card_bij`.
TODO: consider deprecating, since this has been unused in mathlib for a long time and is just a
special case of `card_bij`.
-/
theorem card_eq_of_bijective (f : ∀ i, i < n → α) (hf : ∀ a ∈ s, ∃ i, ∃ h : i < n, f i h = a)
    (hf' : ∀ i (h : i < n), f i h ∈ s)
    (f_inj : ∀ i j (hi : i < n) (hj : j < n), f i hi = f j hj → i = j) : #s = n := by
  classical
  have : s = (range n).attach.image fun i => f i.1 (mem_range.1 i.2) := by
    ext a
    suffices _ : a ∈ s ↔ ∃ (i : _) (hi : i ∈ range n), f i (mem_range.1 hi) = a by
      simpa only [mem_image, mem_attach, true_and, Subtype.exists]
    constructor
    exacts [fun ⟨i, hi⟩ => ⟨i, mem_range_self _, rfl⟩, fun ⟨i, hi⟩ => ⟨i, hi⟩⟩
```

Target:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
α : Type u_1
s : Finset α
n : ℕ
f : (i : ℕ) → i < n → α
hf : ∀ a ∈ s, ∃ i, ∃ (h : i < n), f i h = a
hf' : ∀ (i : ℕ) (h : i < n), f i h ∈ s
f_inj : ∀ (i j : ℕ) (hi : i < n) (hj : j < n), f i hi = f j hj → i = j
this : s = image (fun i => f ↑i ⋯) (range n).attach
⊢ #s = n
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Invalid `⟨...⟩` notation: The expected type
  Quot.lift (fun l => a ∈ l) ⋯ s.val
is not an inductive type

Note: This notation can only be used when the expected type is an inductive type with a single constructor
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Invalid `⟨...⟩` notation: The expected type
  Quot.lift (fun l => a ∈ l) ⋯ s.val
is not an inductive type

Note: This notation can only be used when the expected type is an inductive type with a single constructor
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected token '⟩'; expected ']'
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### Unknown name or tactic

Input:

```lean
module

public import Mathlib.Algebra.Order.Group.Nat
public import Mathlib.Algebra.Order.Monoid.NatCast
public import Mathlib.Algebra.Ring.Parity
public import Mathlib.Data.List.Chain

public section

namespace List

namespace IsChain

variable {l : List Bool}

theorem length_div_two_le_count_bool (hl : IsChain (· ≠ ·) l) (b : Bool) :
    length l / 2 ≤ count b l := by
  rw [Nat.div_le_iff_le_mul_add_pred two_pos, ← tsub_le_iff_right]
  rw [two_mul, count_self hl]
```

Target:

```text
<GOALS>
<GOAL>
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
l : List Bool
hl : IsChain (fun x1 x2 => x1 ≠ x2) l
b : Bool
⊢ l.length - (2 - 1) ≤ count b l + count b l
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Unknown identifier `count_self`
</DIAGNOSTIC>
</DIAGNOSTICS>
```
