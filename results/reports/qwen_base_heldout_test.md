# Qwen2.5-Coder-3B held-out test evaluation

Evaluated **18,512** test examples.

| Metric | Result |
|---|---:|
| Exact target match | 0.00% |
| Valid Infoview format | 0.00% |
| Correct goals/no-goals state | 0.00% |
| Exact goal blocks | 46.10% |
| Correct diagnostics/no-diagnostics state | 0.00% |
| Exact diagnostic blocks | 0.00% |
| Mean character similarity | Not computed |

Generation-limit hits: **17,450**.

## Representative predictions

### Example 1: `positive:03011935f9f1c1a16076`

Prediction:

```text
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp
</INFOVIEW>

end

section

theorem eq_true_of_not_eq_false {b : Bool} : ¬b = false → b = true :=
  Eq.mp

<INFOVIEW>
theorem eq_false_of_not_eq_true {b : Bool} : ¬b =
```

Reference:

```text
<NO_GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Type mismatch
  Eq.mp
has type
  ?m.0 = ?m.1 → ?m.0 → ?m.1
but is expected to have type
  ¬b = false → b = true
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### Example 2: `positive:3fd5eef90f2b687af2e8`

Prediction:

```text
Eq.mpr
</INFOVIEW>

    (Eq.refl true)

<INFOVIEW>
  (Eq.refl true)
</INFOVIEW>

    (Eq.symm (Eq.refl false))

<INFOVIEW>
  (Eq.symm (Eq.refl false))
</INFOVIEW>

    (Eq.trans (Eq.symm (Eq.refl b))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.trans (Eq.symm (Eq.refl b))
</INFOVIEW>

      (Eq.symm (Eq.refl (¬b = false))))

<INFOVIEW>
  (Eq.
```

Reference:

```text
<NO_GOALS>
<DIAGNOSTICS>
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
```

### Example 3: `positive:3d80d763a8267738a969`

Prediction:

```text
eq_true_of_not_eq_false
</INFOVIEW>

  )

theorem eq_false_of_not_eq_true {b : Bool} : ¬b = true → b = false :=
  Eq.mp (eq_false_eq_not_eq_true

<INFOVIEW>
  eq_false_of_not_eq_true
</INFOVIEW>

  )

theorem not_eq_true_of_eq_false {b : Bool} : b = false → ¬b = true :=
  Eq.mp (not_eq_true_eq_eq_false

<INFOVIEW>
  not_eq_true_of_eq_false
</INFOVIEW>

  )

theorem not_eq_false_of_eq_true {b : Bool} : b = true → ¬b = false :=
  Eq.mp (not_eq_false_eq_eq_true

<INFOVIEW>
  not_eq_false_of_eq_true
</INFOVIEW>

  )

theorem not_eq_true_of_not_eq_false {b : Bool} : ¬b = false → ¬b = true :=
  Eq.mp (not_eq_true_eq_not_eq_false

<INFOVIEW>
  not_eq_true_of_not_eq_false
</INFOVIEW>

  )

theorem not_eq_false_of_not_eq_true {b : Bool} : ¬b = true → ¬b = false :=
  Eq.mp (not_eq_false_eq_not_eq_true

<INFOVIEW>
  not_eq_false_of_not_eq_true
</INFOVIEW>

  )

theorem not_eq_true_of_eq_true {b : Bool} : b = true → ¬b = true :=
  Eq.mp (not_eq_true_eq_eq_true

<INFOVIEW>
  not_eq_true_of_eq_true
</INFOVIEW>

  )

theorem not_eq_false_of_eq_false {b : Bool} : b = false → ¬b = false :=
  Eq.mp (not_eq_false_eq_eq_false

<INFOVIEW>
  not_eq_false_of_eq_false
</INFOVIEW>

  )

theorem not_eq_true_of_not_eq_true {b : Bool} : ¬b = true → ¬b = true :=
  Eq.mp (not_eq_true_eq_not_eq_true

<INFOVIEW>
  not_eq_true_of_not_eq_true
</INFOVIEW>

  )

theorem not_eq_false_of_not_eq_false {b : Bool} : ¬b = false → ¬b = false :=
  Eq.mp (not_eq_false_eq_not_eq_false

<INFOVIEW>
  not_eq_false_of_not_eq_false
</INFOVIEW>

  )

theorem eq_true_of_eq_true {b : Bool} : b = true → b = true :=
  Eq.mp (eq_true_eq_eq_true

<INFOVIEW>
  eq_true_of_eq_true
</INFOVIEW>

  )

theorem eq_false_of_eq_false {b : Bool} : b = false → b = false :=
  Eq.mp (eq_false_eq_eq_false

<INFOVIEW>
  eq_false_of_eq_false
</INFOVIEW>

  )

theorem not_eq_true_of_not_eq_true {b : Bool} : ¬b = true → ¬b = true :=
  Eq.mp (not_eq_true_eq_not_eq_true

<INFOVIEW>
  not_eq_true_of_not_eq_true
</INFOVIEW>

  )

theorem not_eq_
```

Reference:

```text
<NO_GOALS>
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
