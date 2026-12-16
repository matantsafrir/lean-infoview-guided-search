# Qwen2.5-Coder-3B held-out test error audit

This audit examined all **18,512** test predictions, including all **9880** non-exact cases.

## Main results

| Measure | Count | Rate |
|---|---:|---:|
| Exact full Infoview | 8632 | 46.63% |
| Exact goal blocks | 11260 | 60.83% |
| Correct goals/no-goals state | 17359 | 93.77% |
| Exact diagnostic blocks | 9441 | 51.00% |
| Exact diagnostic severity sequence | 15001 | 81.03% |
| Valid output format | 18458 | 99.71% |
| Generation-limit hits | 54 | 0.29% |

## Mutually exclusive outcome categories

| Category | Count | Rate |
|---|---:|---:|
| Exact | 8632 | 46.63% |
| Formatting only | 9 | 0.05% |
| Invalid or truncated output format | 54 | 0.29% |
| Goals exact; diagnostics differ | 2608 | 14.09% |
| Diagnostics exact; goals differ | 708 | 3.82% |
| Wrong goals/no-goals state | 1147 | 6.20% |
| Wrong number of goals | 401 | 2.17% |
| Wrong goal content | 4953 | 26.76% |

## Exact match by data source

| Source | Examples | Exact | Exact goals | Correct goal state | Exact diagnostics |
|---|---:|---:|---:|---:|---:|
| positive | 14477 | 51.31% | 63.00% | 95.16% | 56.12% |
| reprover | 4035 | 29.84% | 53.01% | 88.80% | 32.61% |

## Results by reference goal state

| Reference state | Examples | Exact | Exact goals | Correct goal state |
|---|---:|---:|---:|---:|
| goals | 9978 | 27.42% | 33.04% | 94.22% |
| no goals | 8534 | 69.09% | 93.31% | 93.25% |

## Interpretation

The model almost always identifies whether Lean still has an active goal, but reproducing the full state exactly is substantially harder. Among non-exact active-goal predictions with the correct number of goals, the most common error is preserving the local context while predicting the wrong target expression.

Positive Mathlib snapshots have a higher exact-match rate than ReProver-generated snapshots. One plausible contributor is that failed-tactic diagnostics are less regular, but this audit does not establish the cause of the gap.

## Active-goal differences

| Difference | Count |
|---|---:|
| Active Goals Match | 568 |
| Contexts Match Targets Differ | 2510 |
| Targets And Contexts Differ | 2066 |
| Targets Match Contexts Differ | 1089 |

## Representative non-exact cases

### `positive:a456c3868548e4e239d3`

- Category: Formatting only
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
n k : ℕ
h : k ≤ n
aux₁ : (fun a ↦ a.1 ≤ k) = (fun a ↦ a.2 ≤ k) ∘ ⇑(Equiv.prodComm ℕ ℕ).symm
aux₂ : ∀ (i j : ℕ), (∃ a b, a + b = k ∧ b = i ∧ a + (n - k) = j) ↔ ∃ a b, a + b = k ∧ a = i ∧ b + (n - k) = j
i snd✝ : ℕ
⊢ (i, snd✝) ∈
    map
      (({ toFun := fun x ↦ x + (n - k), inj' := ⋯ }.prodMap (Embedding.refl ℕ)).trans (Equiv.prodComm ℕ ℕ).toEmbedding)
      (antidiagonal k) ↔
  (i, snd✝) ∈ map ((Embedding.refl ℕ).prodMap { toFun := fun x ↦ x + (n - k), inj' := ⋯ }) (antidiagonal k)
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
n k : ℕ
h : k ≤ n
aux₁ : (fun a ↦ a.1 ≤ k) = (fun a ↦ a.2 ≤ k) ∘ ⇑(Equiv.prodComm ℕ ℕ).symm
aux₂ : ∀ (i j : ℕ), (∃ a b, a + b = k ∧ b = i ∧ a + (n - k) = j) ↔ ∃ a b, a + b = k ∧ a = i ∧ b + (n - k) = j
i snd✝ : ℕ
⊢ (i, snd✝) ∈
      map
        (({ toFun := fun x ↦ x + (n - k), inj' := ⋯ }.prodMap (Embedding.refl ℕ)).trans (Equiv.prodComm ℕ ℕ).toEmbedding)
        (antidiagonal k) ↔
    (i, snd✝) ∈ map ((Embedding.refl ℕ).prodMap { toFun := fun x ↦ x + (n - k), inj' := ⋯ }) (antidiagonal k)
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

Prediction:

```text
<GOALS>
<GOAL>
n k : ℕ
h : k ≤ n
aux₁ : (fun a ↦ a.1 ≤ k) = (fun a ↦ a.2 ≤ k) ∘ ⇑(Equiv.prodComm ℕ ℕ).symm
aux₂ : ∀ (i j : ℕ), (∃ a b, a + b = k ∧ b = i ∧ a + (n - k) = j) ↔ ∃ a b, a + b = k ∧ a = i ∧ b + (n - k) = j
i snd✝ : ℕ
⊢ (i, snd✝) ∈
    map (({ toFun := fun x ↦ x + (n - k), inj' := ⋯ }.prodMap (Embedding.refl ℕ)).trans (Equiv.prodComm ℕ ℕ).toEmbedding)
      (antidiagonal k) ↔
  (i, snd✝) ∈ map ((Embedding.refl ℕ).prodMap { toFun := fun x ↦ x + (n - k), inj' := ⋯ }) (antidiagonal k)
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
n k : ℕ
h : k ≤ n
aux₁ : (fun a ↦ a.1 ≤ k) = (fun a ↦ a.2 ≤ k) ∘ ⇑(Equiv.prodComm ℕ ℕ).symm
aux₂ : ∀ (i j : ℕ), (∃ a b, a + b = k ∧ b = i ∧ a + (n - k) = j) ↔ ∃ a b, a + b = k ∧ a = i ∧ b + (n - k) = j
i snd✝ : ℕ
⊢ (i, snd✝) ∈
      map (({ toFun := fun x ↦ x + (n - k), inj' := ⋯ }.prodMap (Embedding.refl ℕ)).trans (Equiv.prodComm ℕ ℕ).toEmbedding)
        (antidiagonal k) ↔
    (i, snd✝) ∈ map ((Embedding.refl ℕ).prodMap { toFun := fun x ↦ x + (n - k), inj' := ⋯ }) (antidiagonal k)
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

### `positive:b02709361be5ceef6666`

- Category: Formatting only
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
n k : ℕ
h : k ≤ n
aux₁ : (fun a ↦ a.1 ≤ k) = (fun a ↦ a.2 ≤ k) ∘ ⇑(Equiv.prodComm ℕ ℕ).symm
aux₂ : ∀ (i j : ℕ), (∃ a b, a + b = k ∧ b = i ∧ a + (n - k) = j) ↔ ∃ a b, a + b = k ∧ a = i ∧ b + (n - k) = j
i j : ℕ
⊢ (i, j) ∈
    map
      (({ toFun := fun x ↦ x + (n - k), inj' := ⋯ }.prodMap (Embedding.refl ℕ)).trans (Equiv.prodComm ℕ ℕ).toEmbedding)
      (antidiagonal k) ↔
  (i, j) ∈ map ((Embedding.refl ℕ).prodMap { toFun := fun x ↦ x + (n - k), inj' := ⋯ }) (antidiagonal k)
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
n k : ℕ
h : k ≤ n
aux₁ : (fun a ↦ a.1 ≤ k) = (fun a ↦ a.2 ≤ k) ∘ ⇑(Equiv.prodComm ℕ ℕ).symm
aux₂ : ∀ (i j : ℕ), (∃ a b, a + b = k ∧ b = i ∧ a + (n - k) = j) ↔ ∃ a b, a + b = k ∧ a = i ∧ b + (n - k) = j
i j : ℕ
⊢ (i, j) ∈
      map
        (({ toFun := fun x ↦ x + (n - k), inj' := ⋯ }.prodMap (Embedding.refl ℕ)).trans (Equiv.prodComm ℕ ℕ).toEmbedding)
        (antidiagonal k) ↔
    (i, j) ∈ map ((Embedding.refl ℕ).prodMap { toFun := fun x ↦ x + (n - k), inj' := ⋯ }) (antidiagonal k)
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

Prediction:

```text
<GOALS>
<GOAL>
n k : ℕ
h : k ≤ n
aux₁ : (fun a ↦ a.1 ≤ k) = (fun a ↦ a.2 ≤ k) ∘ ⇑(Equiv.prodComm ℕ ℕ).symm
aux₂ : ∀ (i j : ℕ), (∃ a b, a + b = k ∧ b = i ∧ a + (n - k) = j) ↔ ∃ a b, a + b = k ∧ a = i ∧ b + (n - k) = j
i j : ℕ
⊢ (i, j) ∈
    map (({ toFun := fun x ↦ x + (n - k), inj' := ⋯ }.prodMap (Embedding.refl ℕ)).trans (Equiv.prodComm ℕ ℕ).toEmbedding)
      (antidiagonal k) ↔
  (i, j) ∈ map ((Embedding.refl ℕ).prodMap { toFun := fun x ↦ x + (n - k), inj' := ⋯ }) (antidiagonal k)
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
n k : ℕ
h : k ≤ n
aux₁ : (fun a ↦ a.1 ≤ k) = (fun a ↦ a.2 ≤ k) ∘ ⇑(Equiv.prodComm ℕ ℕ).symm
aux₂ : ∀ (i j : ℕ), (∃ a b, a + b = k ∧ b = i ∧ a + (n - k) = j) ↔ ∃ a b, a + b = k ∧ a = i ∧ b + (n - k) = j
i j : ℕ
⊢ (i, j) ∈
      map (({ toFun := fun x ↦ x + (n - k), inj' := ⋯ }.prodMap (Embedding.refl ℕ)).trans (Equiv.prodComm ℕ ℕ).toEmbedding)
        (antidiagonal k) ↔
    (i, j) ∈ map ((Embedding.refl ℕ).prodMap { toFun := fun x ↦ x + (n - k), inj' := ⋯ }) (antidiagonal k)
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

### `positive:1416529b78ee737d5f00`

- Category: Invalid or truncated output format
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
case refine_3
α : Type u_1
inst✝ : DecidableEq α
a : α
l : List α
hl : (a :: l).Nodup
hl' : l.Nodup
hln' : (permsOfList l).Nodup
hmeml : ∀ {f : Equiv.Perm α}, f ∈ permsOfList l → f a = a
i j : ℕ
⊢ ∀ (_hi : i < l.length) (_hj : j < l.length),
  i < j → (List.Disjoint on fun b ↦ List.map (fun f ↦ Equiv.swap a b * f) (permsOfList l)) l[i] l[j]
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case refine_4
α : Type u_1
inst✝ : DecidableEq α
a : α
l : List α
hl : (a :: l).Nodup
hl' : l.Nodup
hln' : (permsOfList l).Nodup
hmeml : ∀ {f : Equiv.Perm α}, f ∈ permsOfList l → f a = a
⊢ (permsOfList l).Disjoint (flatMap (fun b ↦ List.map (fun f ↦ Equiv.swap a b * f) (permsOfList l)) l)
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unsolved goals
case refine_3
α : Type u_1
inst✝ : DecidableEq α
a : α
l : List α
hl : (a :: l).Nodup
hl' : l.Nodup
hln' : (permsOfList l).Nodup
hmeml : ∀ {f : Equiv.Perm α}, f ∈ permsOfList l → f a = a
i j : ℕ
⊢ ∀ (_hi : i < l.length) (_hj : j < l.length),
    i < j → (List.Disjoint on fun b ↦ List.map (fun f ↦ Equiv.swap a b * f) (permsOfList l)) l[i] l[j]
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
case refine_3
α : Type u_1
inst✝ : DecidableEq α
a : α
l : List α
hl : (a :: l).Nodup
hl' : l.Nodup
hmeml : ∀ {f : Equiv.Perm α}, f ∈ permsOfList l → f a = a
i j : α
⊢ i ≠ j → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) → (Equiv.swap a l[⟨i, ⋯⟩] ⟨i, ⋯⟩ ≠ (Equiv.swap a l[⟨j, ⋯⟩] ⟨j, ⋯⟩) →
```

### `positive:bcbae1ec0eafe9fd797b`

- Category: Invalid or truncated output format
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
case refine_3
α : Type u_1
inst✝ : DecidableEq α
a : α
l : List α
hl : (a :: l).Nodup
hl' : l.Nodup
hln' : (permsOfList l).Nodup
hmeml : ∀ {f : Equiv.Perm α}, f ∈ permsOfList l → f a = a
i j : ℕ
hi : i < l.length
hj : j < l.length
hij : i < j
x : Equiv.Perm α
hx₁ : x ∈ (fun b ↦ List.map (fun f ↦ Equiv.swap a b * f) (permsOfList l)) l[i]
hx₂ : x ∈ (fun b ↦ List.map (fun f ↦ Equiv.swap a b * f) (permsOfList l)) l[j]
f : Equiv.Perm α
hf : f ∈ permsOfList l ∧ Equiv.swap a l[i] * f = x
g : Equiv.Perm α
hg : g ∈ permsOfList l ∧ Equiv.swap a l[j] * g = x
hix : sorry
⊢ False
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case refine_4
α : Type u_1
inst✝ : DecidableEq α
a : α
l : List α
hl : (a :: l).Nodup
hl' : l.Nodup
hln' : (permsOfList l).Nodup
hmeml : ∀ {f : Equiv.Perm α}, f ∈ permsOfList l → f a = a
⊢ (permsOfList l).Disjoint (flatMap (fun b ↦ List.map (fun f ↦ Equiv.swap a b * f) (permsOfList l)) l)
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
unsolved goals
case refine_3
α : Type u_1
inst✝ : DecidableEq α
a : α
l : List α
hl : (a :: l).Nodup
hl' : l.Nodup
hln' : (permsOfList l).Nodup
hmeml : ∀ {f : Equiv.Perm α}, f ∈ permsOfList l → f a = a
i j : ℕ
hi : i < l.length
hj : j < l.length
hij : i < j
x : Equiv.Perm α
hx₁ : x ∈ (fun b ↦ List.map (fun f ↦ Equiv.swap a b * f) (permsOfList l)) l[i]
hx₂ : x ∈ (fun b ↦ List.map (fun f ↦ Equiv.swap a b * f) (permsOfList l)) l[j]
f : Equiv.Perm α
hf : f ∈ permsOfList l ∧ Equiv.swap a l[i] * f = x
g : Equiv.Perm α
hg : g ∈ permsOfList l ∧ Equiv.swap a l[j] * g = x
hix : sorry
⊢ False
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Missing cases:

</DIAGNOSTIC>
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
case refine_3
α : Type u_1
inst✝ : DecidableEq α
a : α
l : List α
hl : (a :: l).Nodup
hl' : l.Nodup
hln' : (permsOfList l).Nodup
hmeml : ∀ {f : Equiv.Perm α}, f ∈ permsOfList l → f a = a
i j : α
hi : i ∈ l
hj : j ∈ l
hij : i ≠ j
x : α
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
f : Equiv.Perm α
hf : f ∈ permsOfList l
g : Equiv.Perm α
hg : g ∈ permsOfList l
h : x = f a
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
h : x = f a
hij : i ≠ j
x : α
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
f : Equiv.Perm α
hf : f ∈ permsOfList l
g : Equiv.Perm α
hg : g ∈ permsOfList l
h : x = f a
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
h : x = f a
hij : i ≠ j
x : α
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
f : Equiv.Perm α
hf : f ∈ permsOfList l
g : Equiv.Perm α
hg : g ∈ permsOfList l
h : x = f a
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
h : x = f a
hij : i ≠ j
x : α
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
f : Equiv.Perm α
hf : f ∈ permsOfList l
g : Equiv.Perm α
hg : g ∈ permsOfList l
h : x = f a
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
h : x = f a
hij : i ≠ j
x : α
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
f : Equiv.Perm α
hf : f ∈ permsOfList l
g : Equiv.Perm α
hg : g ∈ permsOfList l
h : x = f a
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
h : x = f a
hij : i ≠ j
x : α
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
f : Equiv.Perm α
hf : f ∈ permsOfList l
g : Equiv.Perm α
hg : g ∈ permsOfList l
h : x = f a
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
h : x = f a
hij : i ≠ j
x : α
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
f : Equiv.Perm α
hf : f ∈ permsOfList l
g : Equiv.Perm α
hg : g ∈ permsOfList l
h : x = f a
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
h : x = f a
hij : i ≠ j
x : α
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
f : Equiv.Perm α
hf : f ∈ permsOfList l
g : Equiv.Perm α
hg : g ∈ permsOfList l
h : x = f a
hx₁ : x ∈ permsOfList l
hx₂ : x ∈ permsOfList l
h : x = f a
hij : i ≠ j
x : α
hx₁ :
```

### `positive:03011935f9f1c1a16076`

- Category: Goals exact; diagnostics differ
- Source: positive
- Character similarity: not computed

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

### `positive:b11215d2f03d3fc5425b`

- Category: Goals exact; diagnostics differ
- Source: positive
- Character similarity: not computed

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
unexpected end of input; expected ')', '_' or identifier
</DIAGNOSTIC>
</DIAGNOSTICS>
```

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
unexpected end of input; expected ')', '_', '↑', '↥', '⇑' or identifier
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:8b75b76f5b893129d276`

- Category: Diagnostics exact; goals differ
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
f : Bool → Bool
x : Bool
x✝ : ?m.0
h₁ : sorry = x✝
⊢ f (f (f x)) = f x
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

Prediction:

```text
<GOALS>
<GOAL>
f : Bool → Bool
x : Bool
x✝ : ?m.0
⊢ f (f (f x)) = f x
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

### `positive:871349bc0c5d08e1d3d7`

- Category: Diagnostics exact; goals differ
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
case false
f : Bool → Bool
x : Bool
h₁ : f true = false
⊢ f (f (f x)) = f x
</GOAL>
<GOAL>
case true
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x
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
unexpected end of input; expected '['
</DIAGNOSTIC>
</DIAGNOSTICS>
```

Prediction:

```text
<GOALS>
<GOAL>
case false
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x
</GOAL>
<GOAL>
case true
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x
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
unexpected end of input; expected '['
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:0614f686917632091b25`

- Category: Wrong goals/no-goals state
- Source: positive
- Character similarity: not computed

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
p : Prop
d : Decidable p
⊢ decide p = true ↔ p
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
`simp` made no progress
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:afe150d0ed52e0e1da52`

- Category: Wrong goals/no-goals state
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
α : Type u_1
inst✝ : DecidableEq α
ι : Type u_4
s : Set ι
f : ι → Finset α
⊢ (∀ ⦃x : ι⦄, x ∈ s → ∀ ⦃y : ι⦄, y ∈ s → ¬x = y → (Disjoint on f) x y) ↔
  ∀ ⦃i : ι⦄, i ∈ s → ∀ ⦃j : ι⦄, j ∈ s → (f i ∩ f j).Nonempty → i = j
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
α : Type u_1
inst✝ : DecidableEq α
ι : Type u_4
s : Set ι
f : ι → Finset α
⊢ (∀ ⦃x : ι⦄, x ∈ s → ∀ ⦃y : ι⦄, y ∈ s → ¬x = y → (Disjoint on f) x y) ↔
    ∀ ⦃i : ι⦄, i ∈ s → ∀ ⦃j : ι⦄, j ∈ s → (f i ∩ f j).Nonempty → i = j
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
```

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
unexpected end of input; expected ']'
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:49c1df947ae3875c5b26`

- Category: Wrong number of goals
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
case false
f : Bool → Bool
x : Bool
h₁ : f true = false
x✝ : Bool → Bool
h₂ : f = x✝
⊢ x✝ (x✝ (x✝ x)) = x✝ x
</GOAL>
<GOAL>
case true
f : Bool → Bool
x : Bool
h₁ : f true = true
x✝ : Bool → Bool
h₂ : f = x✝
⊢ x✝ (x✝ (x✝ x)) = x✝ x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `cases` failed: major premise type is not an inductive type
  Bool → Bool

Explanation: the `cases` tactic is for constructor-based reasoning as well as for applying custom cases principles with a 'using' clause or a registered '@[cases_eliminator]' theorem. The above type neither is an inductive type nor has a registered theorem.

case false
f : Bool → Bool
x : Bool
h₁ : f true = false
x✝ : Bool → Bool
h₂ : f = x✝
⊢ x✝ (x✝ (x✝ x)) = x✝ x
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Tactic `cases` failed: major premise type is not an inductive type
  Bool → Bool

Explanation: the `cases` tactic is for constructor-based reasoning as well as for applying custom cases principles with a 'using' clause or a registered '@[cases_eliminator]' theorem. The above type neither is an inductive type nor has a registered theorem.

case true
f : Bool → Bool
x : Bool
h₁ : f true = true
x✝ : Bool → Bool
h₂ : f = x✝
⊢ x✝ (x✝ (x✝ x)) = x✝ x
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
f : Bool → Bool
x : Bool
x✝ : Bool → Bool
⊢ f (f (f x)) = f x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `cases` failed: major premise type is not an inductive type
  Bool → Bool

Explanation: the `cases` tactic is for constructor-based reasoning as well as for applying custom cases principles with a 'using' clause or a registered '@[cases_eliminator]' theorem. The above type neither is an inductive type nor has a registered theorem.

f : Bool → Bool
x : Bool
x✝ : Bool → Bool
⊢ f (f (f x)) = f x
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:bff1ee036e1fb74c4741`

- Category: Wrong number of goals
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
case false.false
f : Bool → Bool
x : Bool
h₁ : f true = false
h₂ : f false = false
⊢ f (f (f x)) = f x
</GOAL>
<GOAL>
case false.true
f : Bool → Bool
x : Bool
h₁ : f true = false
h₂ : f false = true
⊢ f (f (f x)) = f x
</GOAL>
<GOAL>
case true.false
f : Bool → Bool
x : Bool
h₁ : f true = true
h₂ : f false = false
⊢ f (f (f x)) = f x
</GOAL>
<GOAL>
case true.true
f : Bool → Bool
x : Bool
h₁ : f true = true
h₂ : f false = true
⊢ f (f (f x)) = f x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case false.false
f : Bool → Bool
x : Bool
h₁ : f true = false
h₂ : f false = false
⊢ f (f (f x)) = f x

case false.true
f : Bool → Bool
x : Bool
h₁ : f true = false
h₂ : f false = true
⊢ f (f (f x)) = f x

case true.false
f : Bool → Bool
x : Bool
h₁ : f true = true
h₂ : f false = false
⊢ f (f (f x)) = f x

case true.true
f : Bool → Bool
x : Bool
h₁ : f true = true
h₂ : f false = true
⊢ f (f (f x)) = f x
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
case false
f : Bool → Bool
x : Bool
h₁ : f true = true
x✝ : Bool → Bool
⊢ f (f (f x)) = f x
</GOAL>
<GOAL>
case true
f : Bool → Bool
x : Bool
h₁ : f true = true
x✝ : Bool → Bool
⊢ f (f (f x)) = f x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `cases` failed: major premise type is not an inductive type
  Bool → Bool

Explanation: the `cases` tactic is for constructor-based reasoning as well as for applying custom cases principles with a 'using' clause or a registered '@[cases_eliminator]' theorem. The above type neither is an inductive type nor has a registered theorem.

case false
f : Bool → Bool
x : Bool
h₁ : f true = true
x✝ : Bool → Bool
⊢ f (f (f x)) = f x
</DIAGNOSTIC>
<DIAGNOSTIC severity="error">
Tactic `cases` failed: major premise type is not an inductive type
  Bool → Bool

Explanation: the `cases` tactic is for constructor-based reasoning as well as for applying custom cases principles with a 'using' clause or a registered '@[cases_eliminator]' theorem. The above type neither is an inductive type nor has a registered theorem.

case true
f : Bool → Bool
x : Bool
h₁ : f true = true
x✝ : Bool → Bool
⊢ f (f (f x)) = f x
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:66a2ee181e17a9784f94`

- Category: Wrong goal content
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
f : Bool → Bool
x : Bool
x✝ : Bool → Bool
h₁ : f = x✝
⊢ x✝ (x✝ (x✝ x)) = x✝ x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `cases` failed: major premise type is not an inductive type
  Bool → Bool

Explanation: the `cases` tactic is for constructor-based reasoning as well as for applying custom cases principles with a 'using' clause or a registered '@[cases_eliminator]' theorem. The above type neither is an inductive type nor has a registered theorem.

f : Bool → Bool
x : Bool
x✝ : Bool → Bool
h₁ : f = x✝
⊢ x✝ (x✝ (x✝ x)) = x✝ x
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
f : Bool → Bool
x : Bool
x✝ : Bool → Bool
⊢ f (f (f x)) = f x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
Tactic `cases` failed: major premise type is not an inductive type
  Bool → Bool

Explanation: the `cases` tactic is for constructor-based reasoning as well as for applying custom cases principles with a 'using' clause or a registered '@[cases_eliminator]' theorem. The above type neither is an inductive type nor has a registered theorem.

f : Bool → Bool
x : Bool
x✝ : Bool → Bool
⊢ f (f (f x)) = f x
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```

### `positive:3088c186659eba5a7608`

- Category: Wrong goal content
- Source: positive
- Character similarity: not computed

Reference:

```text
<GOALS>
<GOAL>
case false
f : Bool → Bool
x : Bool
h₁ : f true = false
⊢ f (f (f x)) = f x
</GOAL>
<GOAL>
case true
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case false
f : Bool → Bool
x : Bool
h₁ : f true = false
⊢ f (f (f x)) = f x

case true
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x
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
case false
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x
</GOAL>
<GOAL>
case true
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x
</GOAL>
</GOALS>
<DIAGNOSTICS>
<DIAGNOSTIC severity="error">
unsolved goals
case false
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x

case true
f : Bool → Bool
x : Bool
h₁ : f true = true
⊢ f (f (f x)) = f x
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<EOF_WHITESPACE>
</DIAGNOSTIC>
<DIAGNOSTIC severity="warning">
<MISSING_END>
</DIAGNOSTIC>
</DIAGNOSTICS>
```
