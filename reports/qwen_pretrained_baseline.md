# Qwen2.5-Coder-3B pretrained baseline

Evaluated **200** fixed validation examples.

| Metric | Result |
|---|---:|
| Exact target match | 0.00% |
| Valid Infoview format | 0.00% |
| Correct goals/no-goals state | 0.00% |
| Correct diagnostics/no-diagnostics state | 0.00% |
| Mean character similarity | 6.35% |

Generation-limit hits: **191**.

## Representative predictions

### Example 1: `positive:211d55b165e4c6302172`

Prediction:

```text
choose_eq_zero_of_lt
</INFOVIEW>

end Nat

end expose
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
<INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>
  <INFOVIEW>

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
exact ⟨b, mem_range_self b⟩
</INFOVIEW>

  rintro ⟨a, ha, rfl⟩
  exact ⟨a, ha⟩

end domRestrict

section domRestrict

theorem codRestrict_range_surjective (f : ι → α) :
    ((range f).codRestrict f mem_range_self).Surjective := by
  rintro ⟨b,

<INFOVIEW>
  exact ⟨b, mem_range_self b⟩
</INFOVIEW>

  rintro ⟨a, ha, rfl⟩
  exact ⟨a, ha⟩

end domRestrict

section domRestrict

theorem codRestrict_range_surjective (f : ι → α) :
    ((range f).codRestrict f mem_range_self).Surjective := by
  rintro ⟨b,

<INFOVIEW>
  exact ⟨b, mem_range_self b⟩
</INFOVIEW>

  rintro ⟨a, ha, rfl⟩
  exact ⟨a, ha⟩

end domRestrict

section domRestrict

theorem codRestrict_range_surjective (f : ι → α) :
    ((range f).codRestrict f mem_range_self).Surjective := by
  rintro ⟨b,

<INFOVIEW>
  exact ⟨b, mem_range_self b⟩
</INFOVIEW>

  rintro ⟨a, ha, rfl⟩
  exact ⟨a, ha⟩

end domRestrict

section domRestrict

theorem codRestrict_range_surjective (f : ι → α) :
    ((range f).codRestrict f mem_range_self).Surjective := by
  rintro ⟨b,

<INFOVIEW>
  exact ⟨b, mem_range_self b⟩
</INFOVIEW>

  rintro ⟨a, ha, rfl⟩
  exact ⟨a, ha⟩

end domRestrict

section domRestrict

theorem codRestrict_range_surjective (f : ι → α) :
    ((range f).codRestrict f mem_range_self).Surjective := by
  rintro ⟨b,

<INFOVIEW>
  exact ⟨b, mem_range_self b⟩
</INFOVIEW>

  rintro ⟨a, ha, rfl⟩
  exact ⟨a, ha⟩

end domRestrict

section domRestrict

theorem codRestrict_range_surjective (f : ι → α) :
    ((range f).codRestrict f mem_range_self).Surjective := by
  rintro ⟨b,

<INFOVIEW>
  exact ⟨b, mem_range_self b⟩
</INFOVIEW>

  rintro ⟨a, ha, rfl⟩
  exact ⟨a, ha⟩

end domRestrict

section domRestrict

theorem codRestrict_range_surjective (f : ι → α) :
    ((range f).codRestrict f mem_range_self).Surjective := by
  rintro ⟨b,

<INFOVIEW>
  exact ⟨b, mem_range_self b⟩
</INFOVIEW>

  rintro ⟨a, ha, rfl⟩
  exact ⟨a, ha⟩

end domRestrict

section domRestrict

theorem codRestrict_range_surjective (f : ι → α) :
    ((range f).codRestric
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
