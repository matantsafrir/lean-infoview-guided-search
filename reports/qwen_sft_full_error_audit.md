# Qwen SFT validation error audit

This audit examined all **200** fixed validation predictions, including all **107** non-exact cases.

## Main results

| Measure | Count | Rate |
|---|---:|---:|
| Exact full Infoview | 93 | 46.50% |
| Exact goal blocks | 117 | 58.50% |
| Correct goals/no-goals state | 183 | 91.50% |
| Exact diagnostic blocks | 103 | 51.50% |
| Exact diagnostic severity sequence | 164 | 82.00% |

## Mutually exclusive outcome categories

| Category | Count | Rate |
|---|---:|---:|
| Exact | 93 | 46.50% |
| Formatting only | 2 | 1.00% |
| Goals exact; diagnostics differ | 23 | 11.50% |
| Diagnostics exact; goals differ | 7 | 3.50% |
| Wrong goals/no-goals state | 17 | 8.50% |
| Wrong number of goals | 4 | 2.00% |
| Wrong goal content | 54 | 27.00% |

## Exact match by data source

| Source | Examples | Exact | Exact rate |
|---|---:|---:|---:|
| positive | 147 | 75 | 51.02% |
| reprover | 53 | 18 | 33.96% |

## Interpretation

The model almost always identifies whether Lean still has an active goal, but reproducing the full state exactly is substantially harder. Among non-exact active-goal predictions with the correct number of goals, the most common error is preserving the local context while predicting the wrong target expression.

Positive Mathlib snapshots have a higher exact-match rate than ReProver-generated snapshots in this sample. One plausible contributor is that failed-tactic diagnostics are less regular, but the sample is too small to establish that explanation.

These 200 examples were used for checkpoint selection, so this is a validation analysis rather than the final performance estimate. The untouched test split supplies that estimate.

## Active-goal differences

| Difference | Count |
|---|---:|
| Active Goals Match | 5 |
| Contexts Match Targets Differ | 35 |
| Targets And Contexts Differ | 18 |
| Targets Match Contexts Differ | 8 |

## Representative non-exact cases

### `positive:7c5ff8cf2804eceee3c7`

- Category: Formatting only
- Source: positive
- Character similarity: 99.87%

Reference:

```text
<GOALS>
<GOAL>
case zero
b : ℕ
⊢ ∀ (n : ℕ) (l1 l2 : List Char), l1.length = l2.length → (b.toDigitsCore 0 n l1).length = (b.toDigitsCore 0 n l2).length
</GOAL>
<GOAL>
case succ
b n✝ : ℕ
a✝ : ∀ (n : ℕ) (l1 l2 : List Char), l1.length = l2.length → (b.toDigitsCore n✝ n l1).length = (b.toDigitsCore n✝ n l2).length
⊢ ∀ (n : ℕ) (l1 l2 : List Char),
  l1.length = l2.length → (b.toDigitsCore (n✝ + 1) n l1).length = (b.toDigitsCore (n✝ + 1) n l2).length
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Alternative `succ` has not been provided
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Alternative `zero` has not been provided
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
case zero
b : ℕ
⊢ ∀ (n : ℕ) (l1 l2 : List Char), l1.length = l2.length → (b.toDigitsCore 0 n l1).length = (b.toDigitsCore 0 n l2).length
</GOAL>
<GOAL>
case succ
b n✝ : ℕ
a✝ : ∀ (n : ℕ) (l1 l2 : List Char), l1.length = l2.length → (b.toDigitsCore n✝ n l1).length = (b.toDigitsCore n✝ n l2).length
⊢ ∀ (n : ℕ) (l1 l2 : List Char), l1.length = l2.length → (b.toDigitsCore (n✝ + 1) n l1).length = (b.toDigitsCore (n✝ + 1) n l2).length
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Alternative `succ` has not been provided
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Alternative `zero` has not been provided
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `reprover:43a66c79a254b8994912`

- Category: Formatting only
- Source: reprover
- Character similarity: 99.37%

Reference:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `subst` failed: invalid equality proof, it is not of the form (x = t) or (t = x)
  ℤ

a b r v a✝ : ℤ
⊢ a✝ ∈ {x ∈ Ico a b | x ≡ v [ZMOD r]} ↔
    a✝ ∈ map { toFun := fun x => x + v, inj' := ⋯ } ({x ∈ Ico (a - v) (b - v) | r ∣ x})
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `subst` failed: invalid equality proof, it is not of the form (x = t) or (t = x)
  ℤ

a b r v a✝ : ℤ
⊢ a✝ ∈ {x ∈ Ico a b | x ≡ v [ZMOD r]} ↔ a✝ ∈ map { toFun := fun x => x + v, inj' := ⋯ } ({x ∈ Ico (a - v) (b - v) | r ∣ x})
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:5ee06cc54a699dd311c2`

- Category: Goals exact; diagnostics differ
- Source: positive
- Character similarity: 95.93%

Reference:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case neg
α : Type u_2
inst✝ : LinearOrder α
x : α
s : Finset α
s0 : s.erase x = ∅
⊢ (s.erase x).max ≠ ↑x
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
(↥) must have a function type, not
  ¬(s.erase x).max' s0 = x
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ')', '↑', '↥' or '⇑'
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case neg
α : Type u_2
inst✝ : LinearOrder α
x : α
s : Finset α
s0 : ¬(s.erase x).Nonempty
⊢ (s.erase x).max ≠ ↑x
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
(↥) must have a function type, not
  ?m.0 ≠ ?m.1
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ')', '↑', '↥' or '⇑'
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `reprover:a90b92db6fdd2ea9c07f`

- Category: Goals exact; diagnostics differ
- Source: reprover
- Character similarity: 90.24%

Reference:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `rcases` failed: `hs : s.Finite → False` is not an inductive datatype
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `rcases` failed: `hs : ∀ (x : α), x ∈ s → x ∈ t` is not an inductive datatype
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:4fcd472cdb28a8828d24`

- Category: Diagnostics exact; goals differ
- Source: positive
- Character similarity: 94.32%

Reference:

```text
<GOALS>
<GOAL>
α : Type u_1
β : Type u_2
e : PartialEquiv α β
s : Set α
t : Set β
e' : PartialEquiv α β
h : e.IsImage s t
hs : e.source ∩ s = e'.source ∩ s
heq : EqOn (↑e) (↑e') (e.source ∩ s)
x : α
hx : x ∈ e.source ∩ s
hx' : x ∈ e'.source ∩ s
⊢ x = ↑e'.symm (↑e' x)
</GOAL>
</GOALS>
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
```

Prediction:

```text
<GOALS>
<GOAL>
α : Type u_1
β : Type u_2
e : PartialEquiv α β
s : Set α
t : Set β
e' : PartialEquiv α β
h : e.IsImage s t
hs : e.source ∩ s = e'.source ∩ s
heq : EqOn ↑e ↑e' (e.source ∩ s)
x : α
hx' : x ∈ s
hx : x ∈ s
⊢ ↑e.symm (↑e' x) = ↑e.symm (↑e' x)
</GOAL>
</GOALS>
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
```

### `positive:f019fe39f60cc073fbc1`

- Category: Diagnostics exact; goals differ
- Source: positive
- Character similarity: 96.35%

Reference:

```text
<GOALS>
<GOAL>
case neg
n : ℕ
h : ¬n = 0
⊢ 2 * ∑ i ∈ range (n + 1), i * n.choose i = 2 * (n * 2 ^ (n - 1))
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ')', ',' or ':'
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
case neg
n : ℕ
h : ¬n = 0
⊢ 2 * ∑ i ∈ range (n + 1), i * n.choose i = ∑ i ∈ range (n + 1), n
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected ')', ',' or ':'
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:e4bba2fae22f09ff5c5a`

- Category: Wrong goals/no-goals state
- Source: positive
- Character similarity: 73.48%

Reference:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
α : Type u_1
β : Type u_2
H : Infinite (α × β)
⊢ Infinite α ∧ Nonempty β ∨ Nonempty α ∧ Infinite β
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:8e8804b60f2e15e02c3d`

- Category: Wrong goals/no-goals state
- Source: positive
- Character similarity: 35.05%

Reference:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="information">
Goals accomplished!
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
α : Type u_1
s : Finset (Option α)
p : Option α → Prop
⊢ (∀ (a : Option α), a ∈ eraseNone s → p a) ↔ ∀ (a : α), ↑a ∈ s → p a
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
`simp` made no progress
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `reprover:097deea6488b7935e6da`

- Category: Wrong number of goals
- Source: reprover
- Character similarity: 45.98%

Reference:

```text
<GOALS>
<GOAL>
case pos
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : r = a
h✝ : b = a
⊢ b = a
</GOAL>
<GOAL>
case neg
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : r = a
h✝¹ : ¬b = a
h✝ : ¬b = b
⊢ b = a
</GOAL>
<GOAL>
case pos
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : ¬r = a
h✝¹ : r = b
h✝ : a = a
⊢ b = r
</GOAL>
<GOAL>
case pos
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : ¬r = a
h✝² : r = b
h✝¹ : ¬a = a
h✝ : a = b
⊢ a = r
</GOAL>
<GOAL>
case neg
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : ¬r = a
h✝² : r = b
h✝¹ : ¬a = a
h✝ : ¬a = b
⊢ a = r
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
`simp` made no progress
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
`simp` made no progress
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
`simp` made no progress
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
case pos
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : r = a
⊢ b = r
</GOAL>
<GOAL>
case neg
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : ¬r = a
⊢ r = r
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case pos
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : r = a
⊢ b = r

case neg
α : Sort u_1
inst✝ : DecidableEq α
r a b : α
h : ¬r = a
⊢ r = r
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:b7f918dc4abe410a1168`

- Category: Wrong number of goals
- Source: positive
- Character similarity: 63.80%

Reference:

```text
<GOALS>
<GOAL>
n r : ℕ
hr : r ≤ n / 2
⊢ n.choose r ≤ n.choose (n / 2)
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Invalid target: Index in target's type is not a variable (consider using the `cases` tactic instead)
  n / 2
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
case refl
n r : ℕ
⊢ n.choose r ≤ n.choose (n / 2)
</GOAL>
<GOAL>
case step
n r m✝ : ℕ
a✝ : m✝ < n / 2
a_ih✝ : n.choose r ≤ n.choose m✝
⊢ n.choose r ≤ n.choose (n / 2)
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case refl
n r : ℕ
⊢ n.choose r ≤ n.choose (n / 2)

case step
n r m✝ : ℕ
a✝ : m✝ < n / 2
a_ih✝ : n.choose r ≤ n.choose m✝
⊢ n.choose r ≤ n.choose (n / 2)
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:a3034af1101f08cdca25`

- Category: Wrong goal content
- Source: positive
- Character similarity: 66.46%

Reference:

```text
<GOALS>
<GOAL>
case a
n : ℕ
h : ¬n = 0
x✝ : ℕ
h' : x✝ ∈ range (n + 1)
⊢ (n - x✝) * n.choose x✝ + x✝ * n.choose x✝ = n * n.choose x✝
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case neg.calc.step
n : ℕ
h : ¬n = 0
⊢ ∑ i ∈ range (n + 1), n * n.choose i = 2 * (n * 2 ^ (n - 1))
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unsolved goals
case a
n : ℕ
h : ¬n = 0
x✝ : ℕ
h' : x✝ ∈ range (n + 1)
⊢ (n - x✝) * n.choose x✝ + x✝ * n.choose x✝ = n * n.choose x✝
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
case a
n : ℕ
h : ¬n = 0
x✝ : ℕ
h' : x✝ ∈ range (n + 1)
⊢ (n - x✝) * n.choose x✝ = n * n.choose x✝
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case a
n : ℕ
h : ¬n = 0
x✝ : ℕ
h' : x✝ ∈ range (n + 1)
⊢ (n - x✝) * n.choose x✝ = n * n.choose x✝
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `reprover:e1447c3af60829b987f8`

- Category: Wrong goal content
- Source: reprover
- Character similarity: 73.16%

Reference:

```text
<GOALS>
<GOAL>
case succ
x b : ℕ
h : 1 < b + 2
hxb : x < b + 2
n✝ : ℕ
hxy : x ≠ 0 ∨ n✝ + 1 ≠ 0
⊢ x < b + 1 + 1 ∧ (b + 2).digitsAux ⋯ ((x + (n✝ + 1) * (b + 2)) / (b + 2)) = (b + 2).digitsAux ⋯ (n✝ + 1)
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case succ
x b : ℕ
h : 1 < b + 2
hxb : x < b + 2
n✝ : ℕ
hxy : x ≠ 0 ∨ n✝ + 1 ≠ 0
⊢ x < b + 1 + 1 ∧ (b + 2).digitsAux ⋯ ((x + (n✝ + 1) * (b + 2)) / (b + 2)) = (b + 2).digitsAux ⋯ (n✝ + 1)

case succ.w
x b : ℕ
h : 1 < b + 2
hxb : x < b + 2
n✝ : ℕ
hxy : x ≠ 0 ∨ n✝ + 1 ≠ 0
⊢ 0 < x + (b + 2) * (n✝ + 1)
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
case succ
b : ℕ
h : 1 < b + 2
n✝ : ℕ
hxb : n✝ + 1 < b + 2
hxy : n✝ + 1 ≠ 0
⊢ (b + 2).digitsAux 1 (n✝ + 1) = (b + 2) :: (b + 2).digitsAux 1 n✝
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case succ
b : ℕ
h : 1 < b + 2
n✝ : ℕ
hxb : n✝ + 1 < b + 2
hxy : n✝ + 1 ≠ 0
⊢ (b + 2).digitsAux 1 (n✝ + 1) = (b + 2) :: (b + 2).digitsAux 1 n✝
</DIAGNOSTIC>
</DIAGNOSTICS>
```
