# ReProver tactic-outcome audit samples

Examples are selected deterministically. The `unchanged` label is provisional until a same-path Lean recheck.

## error

### 1. `cccee2988b80d83c77bb`

- Split: `train`
- Parent proof: `324168c6d1d39828dd80`
- Candidate rank: 3
- Insertion location: `after_by`
- ReProver category: `unknown_name_or_tactic`
- Tactic: `induction' n using Nat.strong_induction_on with n h`

Before:

````text
n : ℕ
⊢ n.pred = n.ppred.getD 0
````

After:

````text
<NO_GOALS>
````

### 2. `a87021dc3db01aadbced`

- Split: `test`
- Parent proof: `286cda5c51e14f3d2351`
- Candidate rank: 2
- Insertion location: `after_by`
- ReProver category: `unknown_name_or_tactic`
- Tactic: `simp_rw [erase_eq, sdiff_erase]`

Before:

````text
α : Type u_1
inst✝ : DecidableEq α
s t : Finset α
a : α
⊢ (s \ t).erase a = s.erase a \ t.erase a
````

After:

````text
α : Type u_1
inst✝ : DecidableEq α
s t : Finset α
a : α
⊢ (s \ t) \ {a} = (s \ {a}) \ (t \ {a})
````

### 3. `566bb8ac625a0bbd54fa`

- Split: `train`
- Parent proof: `ed1e180ca564a9932ac4`
- Candidate rank: 3
- Insertion location: `inline`
- ReProver category: `unknown_name_or_tactic`
- Tactic: `cases n₁`

Before:

````text
case inr
α : Type u_1
sel : Set α → Option α
n₁ n₂ : ℕ
a : α
s : Set α
h_sel : ∀ (s : Set α) (a : α), sel s = some a → a ∈ s
h₁ : enumerate sel s n₁ = some a
h₂ : enumerate sel s n₂ = some a
this : n₁ ≤ n₂ → n₁ = n₂
hn : n₂ < n₁
⊢ n₁ = n₂

α : Type u_1
sel : Set α → Option α
n₁ n₂ : ℕ
a : α
s : Set α
h_sel : ∀ (s : Set α) (a : α), sel s = some a → a ∈ s
h₁ : enumerate sel s n₁ = some a
h₂ : enumerate sel s n₂ = some a
hn : n₁ ≤ n₂
⊢ n₁ = n₂
````

After:

````text
α : Type u_1
sel : Set α → Option α
n₁ n₂ : ℕ
a : α
s : Set α
h_sel : ∀ (s : Set α) (a : α), sel s = some a → a ∈ s
h₁ : enumerate sel s n₁ = some a
h₂ : enumerate sel s n₂ = some a
⊢ n₁ = n₂
````

### 4. `06f2a650cff8a36450c9`

- Split: `validation`
- Parent proof: `8204e5da84bb7e640cc1`
- Candidate rank: 4
- Insertion location: `after_by`
- ReProver category: `unknown_name_or_tactic`
- Tactic: `cases fintypeOfFinite H`

Before:

````text
α : Sort u_4
β : Sort u_5
inst✝ : Finite β
f : α → β
H : Injective f
⊢ Finite α
````

After:

````text
α : Sort u_4
β : Sort u_5
inst✝ : Finite β
f : α → β
H : Injective f
x✝ : ?m.0
⊢ Finite α
````

### 5. `dd96e22a1ae8a32b3fd2`

- Split: `train`
- Parent proof: `c3305a0163605beccdc7`
- Candidate rank: 5
- Insertion location: `inline`
- ReProver category: `unknown_name_or_tactic`
- Tactic: `rw [← abv.map_mul, abv.map_mul]`

Before:

````text
R : Type u_1
S : Type u_2
inst✝³ : Ring R
inst✝² : CommRing S
inst✝¹ : LinearOrder S
inst✝ : IsStrictOrderedRing S
abv : AbsoluteValue R S
x : ℤˣ
y : R
⊢ abv (x • y) = abv y
````

After:

````text
<NO_GOALS>
````

### 6. `e8ca192d20a81bb0bb65`

- Split: `test`
- Parent proof: `17b44f970eb6541fdf67`
- Candidate rank: 5
- Insertion location: `after_by`
- ReProver category: `recognized_tactic_failure`
- Tactic: `rw [coprime_iff_gcd_eq_one, hp.gcd_eq_one]`

Before:

````text
p a b : ℕ
hp : Prime p
hb : b < p
ha : a ≤ b
⊢ p.Coprime (b.choose a)
````

After:

````text
p a b : ℕ
hp : Prime p
hb : b < p
ha : a ≤ b
⊢ p.gcd (b.choose a) = 1
````

### 7. `9a0fa525d3f22b13ed10`

- Split: `train`
- Parent proof: `4c4a94db4c189d0fd3ca`
- Candidate rank: 1
- Insertion location: `inline`
- ReProver category: `unknown_name_or_tactic`
- Tactic: `constructor`

Before:

````text
k : ℕ
P : ℕ → Prop
inst✝ : DecidablePred P
⊢ (Exists fun ⦃n⦄ ↦ 0 < n ∧ n ≤ k ∧ P n) ↔ Exists fun ⦃n⦄ ↦ 0 < n ∧ n ≤ k ∧ P n
````

After:

````text
k : ℕ
P : ℕ → Prop
inst✝ : DecidablePred P
⊢ (¬∀ ⦃n : ℕ⦄, 0 < n → n ≤ k → ¬P n) ↔ ∃ n, 0 < n ∧ n ≤ k ∧ P n
````

### 8. `5ebe6573876d3cc8c422`

- Split: `train`
- Parent proof: `303db50c08d1f94ecbb3`
- Candidate rank: 1
- Insertion location: `after_by`
- ReProver category: `unknown_name_or_tactic`
- Tactic: `rw [lt_iff_le_and_ne, sqrt_ne_zero]`

Before:

````text
m n : ℕ
⊢ m.sqrt < n ↔ m < n ^ 2
````

After:

````text
m n : ℕ
⊢ m.sqrt < n ↔ m < n ^ 2
````

### 9. `bb796d96086f7f5cb18a`

- Split: `train`
- Parent proof: `7614d8300ec46ee2aa14`
- Candidate rank: 4
- Insertion location: `inline`
- ReProver category: `invalid_syntax`
- Tactic: `exacts [isLeft_inl_iff.symm, isLeft_inr_iff.symm]`

Before:

````text
case inl
α : Type u_1
β : Type u_2
val✝ : α
⊢ Sum.inl val✝ ∈ range Sum.inl ↔ Sum.inl val✝ ∈ {x | x.isLeft = true}

case inr
α : Type u_1
β : Type u_2
val✝ : β
⊢ Sum.inr val✝ ∈ range Sum.inl ↔ Sum.inr val✝ ∈ {x | x.isLeft = true}
````

After:

````text
<NO_GOALS>
````

### 10. `24611f32feda7813b559`

- Split: `train`
- Parent proof: `4900da727e9996ef00e0`
- Candidate rank: 3
- Insertion location: `after_by`
- ReProver category: `unknown_name_or_tactic`
- Tactic: `simp only [← Ici_inter_Iio, iUnion_eq_iInter_Ici, iUnion_eq_iInter_Ici]`

Before:

````text
ι : Sort u
α : Type v
inst✝ : LinearOrder α
f : ι → α
a : α
⊢ ⋃ i, Ico (f i) a = Iio a ↔ ∀ x < a, ∃ i, f i ≤ x
````

After:

````text
ι : Sort u
α : Type v
inst✝ : LinearOrder α
f : ι → α
a : α
⊢ ⋃ i, Ici (f i) ∩ Iio a = Iio a ↔ ∀ x < a, ∃ i, f i ≤ x
````

## unchanged

### 1. `0701a3f2b11b9d00a310`

- Split: `train`
- Parent proof: `9f7b753c6bf584f2307d`
- Candidate rank: 2
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `norm_cast`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
K : Type u_1
inst✝¹ : DivisionRing K
inst✝ : NeZero 2
a : ℕ
⊢ ↑(a.choose 2) = ↑a * (↑a - 1) / 2
````

After:

````text
K : Type u_1
inst✝¹ : DivisionRing K
inst✝ : NeZero 2
a : ℕ
⊢ ↑(a.choose 2) = ↑a * (↑a - 1) / 2
````

### 2. `2a43f8e190a4a51c28f6`

- Split: `train`
- Parent proof: `ef4860d269009a46d49c`
- Candidate rank: 2
- Insertion location: `inline`
- ReProver category: `accepted_with_open_goals`
- Tactic: `split_ifs`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
case e_g
a b : ℕ
ha : a ≠ 0
hb : b ≠ 0
p n : ℕ
⊢ ((if b.factorization p ≤ a.factorization p then p ^ n else 1) *
    if b.factorization p ≤ a.factorization p then 1 else p ^ n) =
  p ^ n
````

After:

````text
case e_g
a b : ℕ
ha : a ≠ 0
hb : b ≠ 0
p n : ℕ
⊢ ((if b.factorization p ≤ a.factorization p then p ^ n else 1) *
    if b.factorization p ≤ a.factorization p then 1 else p ^ n) =
  p ^ n
````

### 3. `439a21c07ac92199c9fa`

- Split: `train`
- Parent proof: `f2a9f97b78e16cea96b1`
- Candidate rank: 2
- Insertion location: `inline`
- ReProver category: `accepted_with_open_goals`
- Tactic: `rfl`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
α : Type u_1
β : Type u_2
s : Finset α
t : Finset β
x : α
⊢ x ∈ (s.disjSum t).toLeft ↔ x ∈ s
````

After:

````text
α : Type u_1
β : Type u_2
s : Finset α
t : Finset β
x : α
⊢ x ∈ (s.disjSum t).toLeft ↔ x ∈ s
````

### 4. `1f18be965450ebf09743`

- Split: `train`
- Parent proof: `223a01a68d0e6f1aec34`
- Candidate rank: 3
- Insertion location: `inline`
- ReProver category: `accepted_with_open_goals`
- Tactic: `rfl`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
α : Type u_1
β : Type u_2
s : Finset α
t : Finset β
x : β
⊢ x ∈ (s.disjSum t).toRight ↔ x ∈ t
````

After:

````text
α : Type u_1
β : Type u_2
s : Finset α
t : Finset β
x : β
⊢ x ∈ (s.disjSum t).toRight ↔ x ∈ t
````

### 5. `6527fbb8795d13a793bb`

- Split: `train`
- Parent proof: `d55fd4b0db6928b74b67`
- Candidate rank: 2
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `rw [← Nat.mod_add_div n a, Nat.mod_add_div n a]`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
α : Type u_1
f : ℕ → α
a : ℕ
hf : Periodic f a
n : ℕ
⊢ f (n % a) = f n
````

After:

````text
α : Type u_1
f : ℕ → α
a : ℕ
hf : Periodic f a
n : ℕ
⊢ f (n % a) = f n
````

### 6. `9e3691ea9dac55bfef36`

- Split: `train`
- Parent proof: `6e1483b922a0848f8c0f`
- Candidate rank: 2
- Insertion location: `inline`
- ReProver category: `accepted_with_open_goals`
- Tactic: `cases x`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
case h.fst
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : β × δ
⊢ (↑(e.prod e').symm x).1 = (↑(e.symm.prod e'.symm) x).1

case h.snd
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : β × δ
⊢ (↑(e.prod e').symm x).2 = (↑(e.symm.prod e'.symm) x).2

case hsymm.fst
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : α × γ
⊢ (↑(e.prod e').symm.symm x).1 = (↑(e.symm.prod e'.symm).symm x).1

case hsymm.snd
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : α × γ
⊢ (↑(e.prod e').symm.symm x).2 = (↑(e.symm.prod e'.symm).symm x).2

case hs
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : β × δ
⊢ x ∈ (e.prod e').symm.source ↔ x ∈ (e.symm.prod e'.symm).source
````

After:

````text
case h.fst
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : β × δ
⊢ (↑(e.prod e').symm x).1 = (↑(e.symm.prod e'.symm) x).1

case h.snd
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : β × δ
⊢ (↑(e.prod e').symm x).2 = (↑(e.symm.prod e'.symm) x).2

case hsymm.fst
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : α × γ
⊢ (↑(e.prod e').symm.symm x).1 = (↑(e.symm.prod e'.symm).symm x).1

case hsymm.snd
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : α × γ
⊢ (↑(e.prod e').symm.symm x).2 = (↑(e.symm.prod e'.symm).symm x).2

case hs
α : Type u_1
β : Type u_2
γ : Type u_3
δ : Type u_4
e : PartialEquiv α β
e' : PartialEquiv γ δ
x : β × δ
⊢ x ∈ (e.prod e').symm.source ↔ x ∈ (e.symm.prod e'.symm).source
````

### 7. `d21d75dcb83a143511bd`

- Split: `validation`
- Parent proof: `03fa1ec347c131b0bfc6`
- Candidate rank: 1
- Insertion location: `line_break`
- ReProver category: `accepted_with_open_goals`
- Tactic: `push_cast`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
α : Type u_1
inst✝² : Semifield α
inst✝¹ : LinearOrder α
inst✝ : IsStrictOrderedRing α
r n : ℕ
⊢ ↑(n + 1 - r) ^ r ≤ ↑r ! * ↑(n.choose r)

α : Type u_1
inst✝² : Semifield α
inst✝¹ : LinearOrder α
inst✝ : IsStrictOrderedRing α
r n : ℕ
⊢ 0 < ↑r !
````

After:

````text
α : Type u_1
inst✝² : Semifield α
inst✝¹ : LinearOrder α
inst✝ : IsStrictOrderedRing α
r n : ℕ
⊢ ↑(n + 1 - r) ^ r ≤ ↑r ! * ↑(n.choose r)

α : Type u_1
inst✝² : Semifield α
inst✝¹ : LinearOrder α
inst✝ : IsStrictOrderedRing α
r n : ℕ
⊢ 0 < ↑r !
````

### 8. `3c1be294820d1b16d950`

- Split: `train`
- Parent proof: `693de74e6269307d5186`
- Candidate rank: 3
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `simp [map_eq_image]`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
α : Type u_3
β : Type u_4
inst✝ : Fintype α
u : Finset (α ⊕ β)
⊢ u.toLeft = univ ↔ map Function.Embedding.inl univ ⊆ u
````

After:

````text
α : Type u_3
β : Type u_4
inst✝ : Fintype α
u : Finset (α ⊕ β)
⊢ u.toLeft = univ ↔ map Function.Embedding.inl univ ⊆ u
````

### 9. `2b7908595494a4f5aa71`

- Split: `train`
- Parent proof: `c45ed18fd34f7be3b8ff`
- Candidate rank: 4
- Insertion location: `inline`
- ReProver category: `accepted_with_open_goals`
- Tactic: `exact mem_disjSum_singleton x`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
case inl
α : Type u_1
β : Type u_2
u : Finset (α ⊕ β)
x : α
⊢ inl x ∈ u.toLeft.disjSum u.toRight ↔ inl x ∈ u

case inr
α : Type u_1
β : Type u_2
u : Finset (α ⊕ β)
x : β
⊢ inr x ∈ u.toLeft.disjSum u.toRight ↔ inr x ∈ u
````

After:

````text
case inl
α : Type u_1
β : Type u_2
u : Finset (α ⊕ β)
x : α
⊢ inl x ∈ u.toLeft.disjSum u.toRight ↔ inl x ∈ u

case inr
α : Type u_1
β : Type u_2
u : Finset (α ⊕ β)
x : β
⊢ inr x ∈ u.toLeft.disjSum u.toRight ↔ inr x ∈ u
````

### 10. `b566d5faee02bb8c4abd`

- Split: `train`
- Parent proof: `1f59efbcd4a19c277749`
- Candidate rank: 1
- Insertion location: `inline`
- ReProver category: `accepted_with_open_goals`
- Tactic: `simp`
- Goal comparison: stable=True, printer-normalized=True

Before:

````text
α : Type u_1
β : Type u_2
u v : Finset (α ⊕ β)
inst✝¹ : DecidableEq α
inst✝ : DecidableEq β
x : α
⊢ x ∈ (u ∩ v).toLeft ↔ x ∈ u.toLeft ∩ v.toLeft
````

After:

````text
α : Type u_1
β : Type u_2
u v : Finset (α ⊕ β)
inst✝¹ : DecidableEq α
inst✝ : DecidableEq β
x : α
⊢ x ∈ (u ∩ v).toLeft ↔ x ∈ u.toLeft ∩ v.toLeft
````

## changed_open

### 1. `9ba7930f4ffec5c353ef`

- Split: `train`
- Parent proof: `92210e10c9a53dda4725`
- Candidate rank: 3
- Insertion location: `line_break`
- ReProver category: `accepted_with_open_goals`
- Tactic: `constructor <;> intro h`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
a b r : ℤ
hr : 0 < r
x : ℤ
⊢ ((a ≤ x ∧ x < b) ∧ ∃ c, x = c * r) ↔ ∃ a_1, (a ≤ a_1 * r ∧ a_1 * r < b) ∧ { toFun := fun x ↦ x * r, inj' := ⋯ } a_1 = x
````

After:

````text
case mp
a b r : ℤ
hr : 0 < r
x : ℤ
h : (a ≤ x ∧ x < b) ∧ ∃ c, x = c * r
⊢ ∃ a_1, (a ≤ a_1 * r ∧ a_1 * r < b) ∧ { toFun := fun x => x * r, inj' := ⋯ } a_1 = x

case mpr
a b r : ℤ
hr : 0 < r
x : ℤ
h : ∃ a_1, (a ≤ a_1 * r ∧ a_1 * r < b) ∧ { toFun := fun x => x * r, inj' := ⋯ } a_1 = x
⊢ (a ≤ x ∧ x < b) ∧ ∃ c, x = c * r
````

### 2. `7c0f6706595024760c3d`

- Split: `validation`
- Parent proof: `a16689848938c19e0ac0`
- Candidate rank: 2
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `simp_rw [coe_image₂]`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
α : Type u_1
β : Type u_3
γ : Type u_5
inst✝ : DecidableEq γ
f f' : α → β → γ
s : Finset α
t : Finset β
h : ∀ a ∈ s, ∀ b ∈ t, f a b = f' a b
⊢ ↑(image₂ f s t) = ↑(image₂ f' s t)
````

After:

````text
α : Type u_1
β : Type u_3
γ : Type u_5
inst✝ : DecidableEq γ
f f' : α → β → γ
s : Finset α
t : Finset β
h : ∀ a ∈ s, ∀ b ∈ t, f a b = f' a b
⊢ image2 f ↑s ↑t = image2 f' ↑s ↑t
````

### 3. `2dc4cd8e2a7895fe0832`

- Split: `train`
- Parent proof: `6d418054a844bf567b82`
- Candidate rank: 1
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `intro x hx y hy hxy`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
α : Type u_1
β : Type u_2
s : Set α
f₁ f₂ : α → β
inst✝¹ : Preorder α
inst✝ : Preorder β
h₁ : StrictMonoOn f₁ s
h : EqOn f₁ f₂ s
⊢ StrictMonoOn f₂ s
````

After:

````text
α : Type u_1
β : Type u_2
s : Set α
f₁ f₂ : α → β
inst✝¹ : Preorder α
inst✝ : Preorder β
h₁ : StrictMonoOn f₁ s
h : EqOn f₁ f₂ s
x : α
hx : x ∈ s
y : α
hy : y ∈ s
hxy : x < y
⊢ f₂ x < f₂ y
````

### 4. `c1c513ed586eebf20cfd`

- Split: `train`
- Parent proof: `5ee3227be9eb5dcdf99f`
- Candidate rank: 2
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `ext`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
⊢ primeFactors 0 = ∅
````

After:

````text
a✝ : ℕ
⊢ a✝ ∈ primeFactors 0 ↔ a✝ ∈ ∅
````

### 5. `68d1e037626825a57793`

- Split: `train`
- Parent proof: `eea280e743d947889f23`
- Candidate rank: 4
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `refine ⟨fun h =>?_, fun h =>?_⟩`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
n : ℕ
⊢ Coprime 2 n ↔ Odd n
````

After:

````text
case refine_1
n : ℕ
h : Coprime 2 n
⊢ Odd n

case refine_2
n : ℕ
h : Odd n
⊢ Coprime 2 n
````

### 6. `1d71b792801274199131`

- Split: `train`
- Parent proof: `3bc2641b33d966a07492`
- Candidate rank: 1
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `symm`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
r : ℕ
s t : ℤ
r' : ℕ
s' t' : ℤ
h : 0 < r
⊢ r.xgcdAux s t r' s' t' = (r' % r).xgcdAux (s' - ↑r' / ↑r * s) (t' - ↑r' / ↑r * t) r s t
````

After:

````text
r : ℕ
s t : ℤ
r' : ℕ
s' t' : ℤ
h : 0 < r
⊢ (r' % r).xgcdAux (s' - ↑r' / ↑r * s) (t' - ↑r' / ↑r * t) r s t = r.xgcdAux s t r' s' t'
````

### 7. `727e00d0d3b4469b48be`

- Split: `test`
- Parent proof: `869bceeb63dd911208d2`
- Candidate rank: 3
- Insertion location: `inline`
- ReProver category: `accepted_with_open_goals`
- Tactic: `intro a ha`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
case a
α : Type u_1
inst✝ : DecidableEq α
u : Finset α
n : ℕ
hn : n < #u
⊢ u ⊆ (powersetCard n.succ u).sup id
````

After:

````text
case a
α : Type u_1
inst✝ : DecidableEq α
u : Finset α
n : ℕ
hn : n < #u
a : α
ha : a ∈ u
⊢ a ∈ (powersetCard n.succ u).sup id
````

### 8. `7be4dc1a9826c7c35c99`

- Split: `train`
- Parent proof: `e92a25c023fb9e0f44cf`
- Candidate rank: 1
- Insertion location: `line_break`
- ReProver category: `accepted_with_open_goals`
- Tactic: `ext`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
α : Type u_1
β : Type u_3
γ : Type u_5
inst✝¹ : DecidableEq γ
f : α → β → γ
s : Finset α
t : Finset β
a : α
inst✝ : DecidableEq α
⊢ image2 f (insert a ↑s) ↑t = (fun b ↦ f a b) '' ↑t ∪ image2 f ↑s ↑t
````

After:

````text
α : Type u_1
β : Type u_3
γ : Type u_5
inst✝¹ : DecidableEq γ
f : α → β → γ
s : Finset α
t : Finset β
a : α
inst✝ : DecidableEq α
x✝ : γ
⊢ x✝ ∈ image2 f (insert a ↑s) ↑t ↔ x✝ ∈ (fun b => f a b) '' ↑t ∪ image2 f ↑s ↑t
````

### 9. `720205aa77cc5051f425`

- Split: `train`
- Parent proof: `645bb0daab128051d3e3`
- Candidate rank: 3
- Insertion location: `after_by`
- ReProver category: `accepted_with_open_goals`
- Tactic: `cases b`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
b : Bool
⊢ (b.toNat == 1) = b
````

After:

````text
case false
⊢ (false.toNat == 1) = false

case true
⊢ (true.toNat == 1) = true
````

### 10. `0722f8275daaaf8314ba`

- Split: `train`
- Parent proof: `22a321a8c15fab3033c2`
- Candidate rank: 4
- Insertion location: `inline`
- ReProver category: `accepted_with_open_goals`
- Tactic: `intro hj`
- Goal comparison: stable=False, printer-normalized=False

Before:

````text
ι : Type u_1
α : ι → Type u_2
s : Finset ι
t : (i : ι) → Finset (α i)
i : ι
a✝ : i ∈ ↑s
j : ι
⊢ j ∈ ↑s → i ≠ j → (Disjoint on fun i ↦ map (Embedding.sigmaMk i) (t i)) i j
````

After:

````text
ι : Type u_1
α : ι → Type u_2
s : Finset ι
t : (i : ι) → Finset (α i)
i : ι
a✝ : i ∈ ↑s
j : ι
intro : j ∈ ↑s
hj : i ≠ j
⊢ (Disjoint on fun i => map (Embedding.sigmaMk i) (t i)) i j
````

## closed

### 1. `0b114bc5d01d6223bb58`

- Split: `train`
- Parent proof: `f0613aa77ef1a0bd088c`
- Candidate rank: 2
- Insertion location: `after_by`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp [multichoose]`

Before:

````text
n : ℕ
⊢ n.multichoose 0 = 1
````

After:

````text
<NO_GOALS>
````

### 2. `d92a9aba795ddb8e3db1`

- Split: `train`
- Parent proof: `4ca4cd9599ab6303463e`
- Candidate rank: 1
- Insertion location: `after_by`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp`

Before:

````text
n : ℕ
i : Fin n
⊢ (finSumNatEquiv n).symm ↑i = Sum.inl i
````

After:

````text
<NO_GOALS>
````

### 3. `a24bf0ed337ba4410827`

- Split: `train`
- Parent proof: `5b6df048d2d6c596dfa3`
- Candidate rank: 5
- Insertion location: `after_by`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp only [mem_preimage, e.left_inv hx]`

Before:

````text
α : Type u_1
β : Type u_2
e : PartialEquiv α β
s : Set α
x : α
hx : x ∈ e.source
⊢ x ∈ ↑e ⁻¹' ↑e.symm ⁻¹' s ↔ x ∈ s
````

After:

````text
<NO_GOALS>
````

### 4. `f5ab640dc68b3dc7c605`

- Split: `test`
- Parent proof: `b85eb679bed0f083040a`
- Candidate rank: 2
- Insertion location: `line_break`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp`

Before:

````text
σ : Type u_1
d : σ →₀ ℕ
s : Finset σ
h : d.support ⊆ s
⊢ (∑ i ∈ s, d i)! / ∏ i ∈ s, (d i)! = (∑ x ∈ s, id (d x))! / ∏ x ∈ s, (d x)!
````

After:

````text
<NO_GOALS>
````

### 5. `f1e6536ce40617d3b39c`

- Split: `validation`
- Parent proof: `5148243721bd6e463604`
- Candidate rank: 1
- Insertion location: `after_by`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp`

Before:

````text
α : Type u_1
s : Finset (Option α)
p : Option α → Prop
⊢ (∀ a ∈ eraseNone s, p (some a)) ↔ ∀ (a : α), some a ∈ s → p (some a)
````

After:

````text
<NO_GOALS>
````

### 6. `70e9a0a7efd2b09178fa`

- Split: `train`
- Parent proof: `bc3d0a27e5e82f7f7444`
- Candidate rank: 1
- Insertion location: `line_break`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp`

Before:

````text
α : Type u_3
s t : Set α
h : s ⊆ t
inst✝ : DecidablePred fun x ↦ x ∈ s
x : ↑t
hx : ¬↑x ∈ s
⊢ (Set.sumDiffSubset h) ((Set.sumDiffSubset h).symm x) = (Set.sumDiffSubset h) (Sum.inr ⟨↑x, ⋯⟩)
````

After:

````text
<NO_GOALS>
````

### 7. `c34f9724a27cb8196b7f`

- Split: `train`
- Parent proof: `a5bad7f1df9bb4efc655`
- Candidate rank: 2
- Insertion location: `inline`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp [addNat]`

Before:

````text
n m : ℕ
i j x✝ : Fin n
⊢ x✝ ∈ (fun x ↦ x.addNat m) ⁻¹' Ioo (i.addNat m) (j.addNat m) ↔ x✝ ∈ Ioo i j
````

After:

````text
<NO_GOALS>
````

### 8. `d782f9f175cc8894a4c6`

- Split: `train`
- Parent proof: `e3d147a4fe89cd8a4ace`
- Candidate rank: 5
- Insertion location: `line_break`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp only [coe_insert, piecewise_insert]`

Before:

````text
ι : Type u_1
π : ι → Sort u_2
s : Finset ι
f g : (i : ι) → π i
inst✝² : (j : ι) → Decidable (j ∈ s)
inst✝¹ : DecidableEq ι
j : ι
inst✝ : (i : ι) → Decidable (i ∈ insert j s)
x✝ : ι
⊢ (↑(insert j s)).piecewise f g x✝ = (insert j ↑s).piecewise f g x✝
````

After:

````text
<NO_GOALS>
````

### 9. `22b65af1df900cb57e1e`

- Split: `train`
- Parent proof: `5b8f78516da19a2f1b6e`
- Candidate rank: 1
- Insertion location: `line_break`
- ReProver category: `accepted_closed_goal`
- Tactic: `omega`

Before:

````text
case refine_2
n k : ℕ
h : k ≤ n
j l : ℕ
hl : l + j = n - k
⊢ l + k + j = n
````

After:

````text
<NO_GOALS>
````

### 10. `40878ff36ffca792e394`

- Split: `train`
- Parent proof: `a79b50ad37b66b340012`
- Candidate rank: 3
- Insertion location: `after_by`
- ReProver category: `accepted_closed_goal`
- Tactic: `simp [image]`

Before:

````text
α : Type u_1
s : Set α
⊢ id '' s = s
````

After:

````text
<NO_GOALS>
````
