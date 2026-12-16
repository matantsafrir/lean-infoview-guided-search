# Qwen2.5-Coder-3B after full three-epoch SFT

Evaluated **200** fixed validation examples.

| Metric | Result |
|---|---:|
| Exact target match | 46.50% |
| Valid Infoview format | 100.00% |
| Correct goals/no-goals state | 91.50% |
| Correct diagnostics/no-diagnostics state | 100.00% |
| Mean character similarity | 88.70% |

Generation-limit hits: **0**.

## Representative predictions

### Example 1: `positive:211d55b165e4c6302172`

Prediction:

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
