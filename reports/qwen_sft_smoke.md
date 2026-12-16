# Qwen2.5-Coder-3B after full-SFT smoke training

Evaluated **200** fixed validation examples.

| Metric | Result |
|---|---:|
| Exact target match | 13.50% |
| Valid Infoview format | 99.50% |
| Correct goals/no-goals state | 76.50% |
| Correct diagnostics/no-diagnostics state | 99.50% |
| Mean character similarity | 74.50% |

Generation-limit hits: **1**.

## Representative predictions

### Example 1: `positive:211d55b165e4c6302172`

Prediction:

```text
<GOALS>
<GOAL>
n k : ℕ
hk : n < k + 1
⊢ (n + 1).choose (k + 1) = 0
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
n k : ℕ
hk : n < k + 1
⊢ (n + 1).choose (k + 1) = 0
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected '=>'
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Reference:

```text
<GOALS>
<GOAL>
n k : ℕ
hk : n + 1 < k + 1
⊢ (n + 1).choose (k + 1) = 0
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
n k : ℕ
hk : n + 1 < k + 1
⊢ (n + 1).choose (k + 1) = 0
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### Example 2: `positive:5ee06cc54a699dd311c2`

Prediction:

```text
<GOALS>
<GOAL>
case pos
α : Type u_2
inst✝ : LinearOrder α
s : Finset α
x : α
s0 : (s.erase x).Nonempty
⊢ (s.erase x).max ≠ x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case neg
α : Type u_2
inst✝ : LinearOrder α
s : Finset α
x : α
s0 : ¬(s.erase x).Nonempty
⊢ (s.erase x).max ≠ x
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unsolved goals
case pos
α : Type u_2
inst✝ : LinearOrder α
s : Finset α
x : α
s0 : (s.erase x).Nonempty
⊢ (s.erase x).max ≠ x
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Missing cases:

</DIAGNOSTIC>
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

### Example 3: `positive:b911df8345a918c0a61e`

Prediction:

```text
<GOALS>
<GOAL>
α : Type u_1
ι : Sort u_4
f : ι → α
b : α
⊢ ∃ a, (f a).codRestrict f b = b
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
α : Type u_1
ι : Sort u_4
f : ι → α
b : α
⊢ ∃ a, (f a).codRestrict f b = b
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unexpected end of input; expected '⟩'
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Reference:

```text
<GOALS>
<GOAL>
α : Type u_1
ι : Sort u_5
f : ι → α
⊢ Surjective (codRestrict f (range f) ⋯)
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
unexpected end of input
</DIAGNOSTIC>
</DIAGNOSTICS>
```
