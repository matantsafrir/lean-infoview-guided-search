# Positive dataset audit samples

Each entry is an exact model-facing input/target pair. Selection is deterministic and stratified by mathematical area and cursor kind.

## 1. bool / completion

- Declaration: `of_decide_false`
- Module: `Mathlib.Data.Bool.Basic`
- Record ID: `22f164f4a99408279b85`
- Cursor index: 6
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Logic.Basic
public import Mathlib.Order.Defs.LinearOrder

@[expose] public section

namespace Bool

section

theorem of_decide_false {p : Prop} [Decidable p] : decide p = false → ¬p :=
  (decide_false_iff p).1

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 2. bool / prefix

- Declaration: `injective_iff`
- Module: `Mathlib.Data.Bool.Basic`
- Record ID: `8d186f6a3922882dd315`
- Cursor index: 20
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Logic.Basic
public import Mathlib.Order.Defs.LinearOrder

@[expose] public section

namespace Bool

attribute [simp] xor_assoc

@[simp]
theorem injective_iff {α : Sort*} {f : Bool → α} : Function.Injective f ↔ f false ≠ f true :=
  ⟨fun Hinj Heq ↦ false_ne_true (Hinj Heq), fun H x y ↦ by grind [cases Bool
````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ']'
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 3. finite / completion

- Declaration: `Finite.image2`
- Module: `Mathlib.Data.Finite.Prod`
- Record ID: `9248316d0a674fdcfd48`
- Cursor index: 9
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Data.Set.Finite.Basic
public import Mathlib.Data.Fintype.Prod
public import Mathlib.Data.Fintype.Pi
public import Mathlib.Algebra.Order.Group.Multiset
public import Mathlib.Data.ULift
public import Mathlib.Data.Set.NAry

public section

variable {α β : Type*}

open Set Function

variable {γ : Type*}

namespace Set

section SetFiniteConstructors

section Prod

variable {s : Set α} {t : Set β}

protected theorem Finite.image2 (f : α → β → γ) (hs : s.Finite) (ht : t.Finite) :
    (image2 f s t).Finite := by
  have := hs.to_subtype
  have := ht.to_subtype
  apply toFinite

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 4. finite / prefix

- Declaration: `infinite_image2`
- Module: `Mathlib.Data.Finite.Prod`
- Record ID: `18a598f673cc718cadcc`
- Cursor index: 35
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Data.Set.Finite.Basic
public import Mathlib.Data.Fintype.Prod
public import Mathlib.Data.Fintype.Pi
public import Mathlib.Algebra.Order.Group.Multiset
public import Mathlib.Data.ULift
public import Mathlib.Data.Set.NAry

public section

variable {α β : Type*}

open Set Function

variable {γ : Type*}

namespace Set

variable {s t : Set α}

section Image2

variable {f : α → β → γ} {s : Set α} {t : Set β} {a : α} {b : β}

theorem infinite_image2 (hfs : ∀ b ∈ t, InjOn (fun a => f a b) s) (hft : ∀ a ∈ s, InjOn (f a) t) :
    (image2 f s t).Infinite ↔ s.Infinite ∧ t.Nonempty ∨ t.Infinite ∧ s.Nonempty := by
  refine ⟨fun h => Set.infinite_prod.1 ?_, ?_⟩
  · rw [← image_uncurry_prod] at h
    exact h.of_image _
  · rintro (⟨hs, b, hb⟩
````

### Target

````text
<GOALS>
<GOAL>
case refine_2.inl
α : Type u_1
β : Type u_2
γ : Type u_3
f : α → β → γ
s : Set α
t : Set β
hfs : ∀ b ∈ t, InjOn (fun a ↦ f a b) s
hft : ∀ a ∈ s, InjOn (f a) t
hs : s.Infinite
b : β
hb : b ∈ t
⊢ (image2 f s t).Infinite
</GOAL>
<GOAL>
case refine_2.inr
α : Type u_1
β : Type u_2
γ : Type u_3
f : α → β → γ
s : Set α
t : Set β
hfs : ∀ b ∈ t, InjOn (fun a ↦ f a b) s
hft : ∀ a ∈ s, InjOn (f a) t
h✝ : t.Infinite ∧ s.Nonempty
⊢ (image2 f s t).Infinite
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case refine_2.inl
α : Type u_1
β : Type u_2
γ : Type u_3
f : α → β → γ
s : Set α
t : Set β
hfs : ∀ b ∈ t, InjOn (fun a ↦ f a b) s
hft : ∀ a ∈ s, InjOn (f a) t
hs : s.Infinite
b : β
hb : b ∈ t
⊢ (image2 f s t).Infinite

case refine_2.inr
α : Type u_1
β : Type u_2
γ : Type u_3
f : α → β → γ
s : Set α
t : Set β
hfs : ∀ b ∈ t, InjOn (fun a ↦ f a b) s
hft : ∀ a ∈ s, InjOn (f a) t
h✝ : t.Infinite ∧ s.Nonempty
⊢ (image2 f s t).Infinite
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ')'
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 5. finset / completion

- Declaration: `disjoint_map`
- Module: `Mathlib.Data.Finset.Image`
- Record ID: `1186a17c1abc27552ce0`
- Cursor index: 13
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Algebra.NeZero
public import Mathlib.Data.Finset.Attach
public import Mathlib.Data.Finset.Disjoint
public import Mathlib.Data.Finset.Erase
public import Mathlib.Data.Finset.Filter
public import Mathlib.Data.Finset.Range
public import Mathlib.Data.Finset.Lattice.Lemmas
public import Mathlib.Data.Finset.SDiff
public import Mathlib.Data.Fintype.Defs

@[expose] public section

variable {α β γ : Type*}

open Multiset

open Function

namespace Finset

section Map

variable {f : α ↪ β} {s : Finset α}

@[simp]
theorem disjoint_map {s t : Finset α} (f : α ↪ β) :
    Disjoint (s.map f) (t.map f) ↔ Disjoint s t :=
  mod_cast Set.disjoint_image_iff f.injective (s := s) (t := t)

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 6. finset / prefix

- Declaration: `fold_ite'`
- Module: `Mathlib.Data.Finset.Fold`
- Record ID: `43cfe63ec019346aa067`
- Cursor index: 33
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Data.Finset.Basic
public import Mathlib.Data.Finset.Image
public import Mathlib.Data.Multiset.Fold
public import Mathlib.Data.Finset.Lattice.Lemmas

@[expose] public section

namespace Finset

open Multiset

variable {α β γ : Type*}

section Fold

variable (op : β → β → β) [hc : Std.Commutative op] [ha : Std.Associative op]

local notation a " * " b => op a b

variable {op} {f : α → β} {b : β} {s : Finset α} {a : α}

/-- A stronger version of `Finset.fold_ite`, but relies on
an explicit proof of idempotency on the seed element, rather
than relying on typeclass idempotency over the whole type. -/
theorem fold_ite' {g : α → β} (hb : op b b = b) (p : α → Prop) [DecidablePred p] :
    Finset.fold op b (fun i => ite (p i) (f i) (g i)) s =
      op (Finset.fold op b f (s.filter p)) (Finset.fold op b g (s.filter fun i => ¬p i)) := by
  classical
    induction s using Finset.induction_on with
    | empty => simp [hb]
    | insert x s hx IH =>
      simp only [Finset.fold_insert hx]
      split_ifs with h
      · have : x
````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case neg
α : Type u_1
β : Type u_2
op : β → β → β
hc : Std.Commutative op
ha : Std.Associative op
f : α → β
b : β
s✝ : Finset α
g : α → β
hb : op b b = b
p : α → Prop
inst✝ : DecidablePred p
x : α
s : Finset α
hx : x ∉ s
IH : fold op b (fun i ↦ if p i then f i else g i) s = op (fold op b f (filter p s)) (fold op b g ({i ∈ s | ¬p i}))
h : ¬p x
⊢ op (g x) (fold op b (fun i ↦ if p i then f i else g i) s) =
    op (fold op b f (filter p (insert x s))) (fold op b g ({i ∈ insert x s | ¬p i}))
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
type expected, got
  (x : α)
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ':=' or '|'
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 7. fintype / completion

- Declaration: `Finite.induction_empty_option`
- Module: `Mathlib.Data.Fintype.Option`
- Record ID: `59fa6c99f5116e5fbf93`
- Cursor index: 27
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Data.Fintype.EquivFin
public import Mathlib.Data.Finset.Option

@[expose] public section

open Function

open Nat

universe u v

variable {α β : Type*}

open Finset

/-- An induction principle for finite types, analogous to `Nat.rec`. It effectively says
that every `Fintype` is either `Empty` or `Option α`, up to an `Equiv`. -/
theorem Finite.induction_empty_option {P : Type u → Prop} (of_equiv : ∀ {α β}, α ≃ β → P α → P β)
    (h_empty : P PEmpty) (h_option : ∀ {α} [Fintype α], P α → P (Option α)) (α : Type u)
    [Finite α] : P α := by
  cases nonempty_fintype α
  refine Fintype.induction_empty_option ?_ ?_ ?_ α
  exacts [fun α β _ => of_equiv, h_empty, @h_option]

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 8. fintype / prefix

- Declaration: `exists_seq_of_forall_finset_exists'`
- Module: `Mathlib.Data.Fintype.Basic`
- Record ID: `07261317df76499c063b`
- Cursor index: 14
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Data.Finite.Defs
public import Mathlib.Data.Finset.BooleanAlgebra
public import Mathlib.Data.Finset.Image
public import Mathlib.Data.Fintype.Defs
public import Mathlib.Data.Fintype.OfMap
public import Mathlib.Data.Fintype.Sets
public import Mathlib.Data.List.FinRange

@[expose] public section

open Function

open Nat

universe u v

variable {α β γ : Type*}

open Finset

/-- Induction principle to build a sequence, by adding one point at a time satisfying a given
symmetric relation with respect to all the previously chosen points.

More precisely, Assume that, for any finite set `s`, one can find another point satisfying
some relation `r` with respect to all the points in `s`. Then one may construct a
function `f : ℕ → α` such that `r (f m) (f n)` holds whenever `m ≠ n`.
We also ensure that all constructed points satisfy a given predicate `P`. -/
theorem exists_seq_of_forall_finset_exists' {α : Type*} (P : α → Prop) (r : α → α → Prop)
    [Std.Symm r] (h : ∀ s : Finset α, (∀ x ∈ s, P x) → ∃ y, P y ∧ ∀ x ∈ s, r x y) :
    ∃ f : ℕ → α, (∀ n, P (f n)) ∧ Pairwise (r on f) := by
  rcases exists_seq_of_forall_finset_exists P r h with ⟨f, hf, hf'⟩
  refine
````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 9. int / completion

- Declaration: `modEq_iff_dvd`
- Module: `Mathlib.Data.Int.ModEq`
- Record ID: `e8c3a04f7857c728bfae`
- Cursor index: 13
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Data.Nat.ModEq
import Mathlib.Data.Int.Cast.Lemmas

@[expose] public section

@[inherit_doc]
notation:50 a " ≡ " b " [ZMOD " n "]" => Int.ModEq n a b

namespace Int

variable {m n a b c d : ℤ}

theorem modEq_iff_dvd : a ≡ b [ZMOD n] ↔ n ∣ b - a := by
  rw [ModEq, eq_comm]
  simp [emod_eq_emod_iff_emod_sub_eq_zero, dvd_iff_emod_eq_zero]

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 10. int / prefix

- Declaration: `Commute.pow_eq_pow_iff_of_coprime`
- Module: `Mathlib.Data.Int.GCD`
- Record ID: `bc57a926378178912cca`
- Cursor index: 132
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Algebra.Divisibility.Basic
public import Mathlib.Algebra.Group.Commute.Units
public import Mathlib.Algebra.Group.Int.Defs
public import Mathlib.Algebra.Group.Nat.Defs
public import Mathlib.Algebra.GroupWithZero.Semiconj
public import Mathlib.Data.Set.Operations
public import Mathlib.Order.Basic
public import Mathlib.Order.Bounds.Defs

@[expose] public section

variable {α : Type*}

section GroupWithZero

variable [GroupWithZero α] {a b : α} {m n : ℕ}

protected lemma Commute.pow_eq_pow_iff_of_coprime (hab : Commute a b) (hmn : m.Coprime n) :
    a ^ m = b ^ n ↔ ∃ c, a = c ^ n ∧ b = c ^ m := by
  refine ⟨fun h ↦ ?_, by rintro ⟨c, rfl, rfl⟩; rw [← pow_mul, ← pow_mul']⟩
  by_cases m = 0; · simp_all
  by_cases n = 0; · simp_all
  by_cases hb : b = 0; · exact ⟨0, by simp_all⟩
  by_cases ha : a = 0; · exact ⟨0, by have := h.symm; simp_all⟩
  refine ⟨a ^ Nat.gcdB m n * b ^ Nat.gcdA m n, ?_, ?_⟩ <;>
  · refine (pow_one _).symm.trans ?_
    conv_lhs => rw [← zpow_natCast, ← hmn, Nat.gcd_eq_gcd_ab]
    simp only [zpow_add₀ ha, zpow_add₀ hb, ← zpow_natCast, (hab.zpow_zpow₀
````

### Target

````text
<GOALS>
<GOAL>
case neg.refine_1
α : Type u_1
inst✝ : GroupWithZero α
a b : α
m n : ℕ
hab : Commute a b
hmn : m.Coprime n
h : a ^ m = b ^ n
h✝¹ : ¬m = 0
h✝ : ¬n = 0
hb : ¬b = 0
ha : ¬a = 0
⊢ a ^ (↑m * m.gcdA n) * a ^ (↑n * m.gcdB n) = (a ^ m.gcdB n * b ^ m.gcdA n) ^ ↑n
</GOAL>
<GOAL>
case neg.refine_2
α : Type u_1
inst✝ : GroupWithZero α
a b : α
m n : ℕ
hab : Commute a b
hmn : m.Coprime n
h : a ^ m = b ^ n
h✝¹ : ¬m = 0
h✝ : ¬n = 0
hb : ¬b = 0
ha : ¬a = 0
⊢ b ^ (↑m * m.gcdA n) * b ^ (↑n * m.gcdB n) = (a ^ m.gcdB n * b ^ m.gcdA n) ^ ↑m
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case neg.refine_1
α : Type u_1
inst✝ : GroupWithZero α
a b : α
m n : ℕ
hab : Commute a b
hmn : m.Coprime n
h : a ^ m = b ^ n
h✝¹ : ¬m = 0
h✝ : ¬n = 0
hb : ¬b = 0
ha : ¬a = 0
⊢ a ^ (↑m * m.gcdA n) * a ^ (↑n * m.gcdB n) = (a ^ m.gcdB n * b ^ m.gcdA n) ^ ↑n
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unsolved goals
case neg.refine_2
α : Type u_1
inst✝ : GroupWithZero α
a b : α
m n : ℕ
hab : Commute a b
hmn : m.Coprime n
h : a ^ m = b ^ n
h✝¹ : ¬m = 0
h✝ : ¬n = 0
hb : ¬b = 0
ha : ¬a = 0
⊢ b ^ (↑m * m.gcdA n) * b ^ (↑n * m.gcdB n) = (a ^ m.gcdB n * b ^ m.gcdA n) ^ ↑m
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
invalid binder name `hab.zpow_zpow₀`, it must be atomic
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
invalid binder name `hab.zpow_zpow₀`, it must be atomic
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ')', ',' or ':'
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 11. interval / completion

- Declaration: `Iic_sdiff_right`
- Module: `Mathlib.Order.Interval.Set.Basic`
- Record ID: `fddea717f3a8f6f3885a`
- Cursor index: 9
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Algebra.Order.IsBotOne
public import Mathlib.Data.Set.Subsingleton
public import Mathlib.Order.BooleanAlgebra.Set
public import Mathlib.Order.Interval.Set.Defs

public section

open Function

open OrderDual (toDual ofDual)

variable {α : Type*}

namespace Set

section PartialOrder

variable [PartialOrder α] {a b c : α}

@[to_dual (attr := simp)]
theorem Iic_sdiff_right : Iic a \ {a} = Iio a :=
  ext fun x => by simp [lt_iff_le_and_ne]

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 12. interval / prefix

- Declaration: `Icc_subset_Icc_union_Ioc`
- Module: `Mathlib.Order.Interval.Set.LinearOrder`
- Record ID: `73c947e24816a5658d8a`
- Cursor index: 2
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Order.Interval.Set.Basic

public section

open Function

namespace Set

variable {α : Type*} [LinearOrder α] {a a₁ a₂ b b₁ b₂ c d : α}

theorem Icc_subset_Icc_union_Ioc : Icc a c ⊆ Icc a b ∪ Ioc b c := fun x hx
````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected '↦', '=>'
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 13. logic / completion

- Declaration: `EqOnSource.source_inter_preimage_eq`
- Module: `Mathlib.Logic.Equiv.PartialEquiv`
- Record ID: `b91be0324c36d567e395`
- Cursor index: 8
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Data.Set.Piecewise
public import Mathlib.Logic.Equiv.Defs
public import Mathlib.Tactic.Core
public import Mathlib.Tactic.Attr.Core

@[expose] public section

open Lean Meta Elab Tactic

open Function Set

variable {α : Type*} {β : Type*} {γ : Type*} {δ : Type*}

attribute [coe] PartialEquiv.toFun

namespace PartialEquiv

variable (e : PartialEquiv α β) (e' : PartialEquiv β γ)

initialize_simps_projections PartialEquiv (toFun → apply, invFun → symm_apply)

/-- Preimages are respected by equivalence. -/
theorem EqOnSource.source_inter_preimage_eq {e e' : PartialEquiv α β} (he : e ≈ e') (s : Set β) :
    e.source ∩ e ⁻¹' s = e'.source ∩ e' ⁻¹' s := by rw [he.eqOn.inter_preimage_eq, source_eq he]

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 14. logic / prefix

- Declaration: `existsUnique_congr`
- Module: `Mathlib.Logic.ExistsUnique`
- Record ID: `e028419fb578573c637a`
- Cursor index: 14
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Init

@[expose] public section

variable {α : Sort*}

theorem existsUnique_congr {p q : α → Prop} (h : ∀ a, p a ↔ q a) : (∃! a, p a) ↔ ∃! a, q a :=
  exists_congr fun _ ↦ and_congr (h _) <| forall_congr' fun _ ↦ imp_congr_left
````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Type mismatch
  imp_congr_left
has type
  (?m.0 ↔ ?m.1) → (?m.0 → ?m.2 ↔ ?m.1 → ?m.2)
but is expected to have type
  (fun a ↦ p a) x✝ → x✝ = x✝¹ ↔ (fun a ↦ q a) x✝ → x✝ = x✝¹
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 15. nat / completion

- Declaration: `dvd_prime_pow`
- Module: `Mathlib.Data.Nat.Prime.Basic`
- Record ID: `20dfcbe6f12438e2728b`
- Cursor index: 12
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Algebra.GroupWithZero.Associated
public import Mathlib.Algebra.Ring.Parity
public import Mathlib.Data.Nat.Prime.Defs

public section

namespace Nat

variable {n : ℕ}

theorem dvd_prime_pow {p : ℕ} (pp : Prime p) {m i : ℕ} : i ∣ p ^ m ↔ ∃ k ≤ m, i = p ^ k := by
  simp_rw [_root_.dvd_prime_pow (prime_iff.mp pp) m, associated_eq_eq]

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 16. nat / prefix

- Declaration: `divisors_filter_squarefree`
- Module: `Mathlib.Data.Nat.Squarefree`
- Record ID: `68794ab3bd5fbfbb1f90`
- Cursor index: 144
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Algebra.Order.BigOperators.GroupWithZero.Finset
public import Mathlib.Algebra.Squarefree.Basic
public import Mathlib.Data.Nat.Factorization.Basic
public import Mathlib.NumberTheory.Divisors
public import Mathlib.RingTheory.UniqueFactorizationDomain.Nat

@[expose] public section

open Finset

namespace Nat

variable {s : Finset ℕ} {m n p : ℕ}

open UniqueFactorizationMonoid

theorem divisors_filter_squarefree {n : ℕ} (h0 : n ≠ 0) :
    {d ∈ n.divisors | Squarefree d}.val =
      (UniqueFactorizationMonoid.normalizedFactors n).toFinset.powerset.val.map fun x =>
        x.val.prod := by
  rw [(Finset.nodup _).ext ((Finset.nodup _).map_on _)]
  · intro a
    simp only [Multiset.mem_filter, Multiset.mem_map, Finset.filter_val, ← Finset.mem_def,
      mem_divisors]
    constructor
    · rintro ⟨⟨an, h0⟩, hsq⟩
      use (UniqueFactorizationMonoid.normalizedFactors a).toFinset
      simp only [Finset.mem_powerset]
      rcases an with ⟨b, rfl⟩
      rw [mul_ne_zero_iff] at h0
      rw [UniqueFactorizationMonoid.squarefree_iff_nodup_normalizedFactors h0.1] at hsq
      rw [Multiset.toFinset_subset, Multiset.toFinset_val, hsq.dedup, ← associated_iff_eq,
        normalizedFactors_mul h0.1 h0.2]
      exact ⟨Multiset.subset_of_le (Multiset.le_add_right _ _), prod_normalizedFactors h0.1⟩
    · rintro ⟨s, hs, rfl⟩
      rw [Finset.mem_powerset, ← Finset.val_le_iff, Multiset.toFinset_val] at hs
      have hs0 : s.val.prod ≠ 0 := by
        rw
````

### Target

````text
<GOALS>
<GOAL>
n : ℕ
h0 : n ≠ 0
s : Finset ℕ
hs : s.val ≤ (normalizedFactors n).dedup
⊢ s.val.prod ≠ 0
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
n : ℕ
h0 : n ≠ 0
⊢ ∀ x ∈ (normalizedFactors n).toFinset.powerset.val,
    ∀ y ∈ (normalizedFactors n).toFinset.powerset.val, x.val.prod = y.val.prod → x = y
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unsolved goals
case mpr
n : ℕ
h0 : n ≠ 0
s : Finset ℕ
hs : s.val ≤ (normalizedFactors n).dedup
hs0 : s.val.prod ≠ 0
⊢ (s.val.prod ∣ n ∧ n ≠ 0) ∧ Squarefree s.val.prod
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unsolved goals
n : ℕ
h0 : n ≠ 0
s : Finset ℕ
hs : s.val ≤ (normalizedFactors n).dedup
⊢ s.val.prod ≠ 0
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected '['
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 17. set / completion

- Declaration: `restrictPreimage_mk`
- Module: `Mathlib.Data.Set.Restrict`
- Record ID: `31b51999a45197e39429`
- Cursor index: 1
- Analysis-only status: `complete`

### Input

````lean
module

public import Mathlib.Data.Set.Image

@[expose] public section

variable {α β γ δ : Type*} {ι : Sort*} {π : α → Type*}

open Equiv Equiv.Perm Function

namespace Set

variable {s s₁ s₂ : Set α} {t t₁ t₂ : Set β} {p : Set γ} {f f₁ f₂ : α → β} {g g₁ g₂ : β → γ}
  {f' f₁' f₂' : β → α} {g' : γ → β} {a : α} {b : β}

section

variable (t)

@[simp]
theorem restrictPreimage_mk (h : a ∈ f ⁻¹' t) : t.restrictPreimage f ⟨a, h⟩ = ⟨f a, h⟩ := rfl

````

### Target

````text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
````

## 18. set / prefix

- Declaration: `nontrivial`
- Module: `Mathlib.Data.Set.PowersetCard`
- Record ID: `fdbf0c38be54ba08f981`
- Cursor index: 26
- Analysis-only status: `error`

### Input

````lean
module

public import Mathlib.Data.ENat.Lattice
public import Mathlib.Data.Set.Card
public import Mathlib.SetTheory.Cardinal.NatCard

@[expose] public section

variable (α : Type*)

variable {α} {n : ℕ}

namespace Set.powersetCard

open Finset Set Function

variable (α n)

variable {α n}

/-- If `0 < n < ENat.card α`, then `powersetCard α n` is nontrivial. -/
theorem nontrivial (h1 : 0 < n) (h2 : n < ENat.card α) :
    Nontrivial (powersetCard α n) := by
  cases fintypeOrInfinite α
  · rw [Set.nontrivial_coe_sort, ← Set.one_lt_ncard_iff_nontrivial, ← Nat.card_coe_set_eq,
      powersetCard.card]
    by_contra!
    rw [Nat.le_one_iff_eq_zero_or_eq_one] at this
    rw [ENat.card_eq_coe_natCard
````

### Target

````text
<GOALS>
<GOAL>
case inl
α : Type u_1
n : ℕ
h1 : 0 < n
h2 : ↑n < ENat.card α
val✝ : Fintype α
this : (Nat.card α).choose n = 0 ∨ (Nat.card α).choose n = 1
⊢ False
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case inr
α : Type u_1
n : ℕ
h1 : 0 < n
h2 : ↑n < ENat.card α
val✝ : Infinite α
⊢ Nontrivial ↑(powersetCard α n)
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Tactic `rewrite` failed: Did not find an occurrence of the pattern
  ENat.card ?α
in the target expression
  False

case inl
α : Type u_1
n : ℕ
h1 : 0 < n
h2 : ↑n < ENat.card α
val✝ : Fintype α
this : (Nat.card α).choose n = 0 ∨ (Nat.card α).choose n = 1
⊢ False
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ']'
</DIAGNOSTIC>
</DIAGNOSTICS>
````
