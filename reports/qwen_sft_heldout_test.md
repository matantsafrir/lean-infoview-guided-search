# Qwen2.5-Coder-3B held-out test evaluation

Evaluated **18,512** test examples.

| Metric | Result |
|---|---:|
| Exact target match | 46.63% |
| Valid Infoview format | 99.71% |
| Correct goals/no-goals state | 93.77% |
| Exact goal blocks | 60.83% |
| Correct diagnostics/no-diagnostics state | 99.79% |
| Exact diagnostic blocks | 51.00% |
| Mean character similarity | Not computed |

Generation-limit hits: **54**.

## Representative predictions

### Example 1: `positive:03011935f9f1c1a16076`

Prediction:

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
