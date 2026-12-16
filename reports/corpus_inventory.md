# Proposed logic-and-set corpus inventory

This is a size estimate only; no Infoview states were collected.

## Scope and selection rule

- Files: every `.lean` file under `Mathlib/Logic/` and `Mathlib/Data/Set/`.
- Proofs: every named theorem or lemma with a parsed proof value.
- Samples: one sample after each proof token, plus one guaranteed completion sample after every declaration.

## Totals

- Candidate files: **112**
- Eligible declarations: **4590**
- Expected token-prefix records: **57734**
- Expected completion records: **4590**
- Expected total records: **62324**

| Area | Files | Eligible declarations | Expected records |
| --- | ---: | ---: | ---: |
| logic | 57 | 1723 | 20998 |
| set | 55 | 2867 | 41326 |

## Files

| Area | Module | Eligible declarations | Expected records |
| --- | --- | ---: | ---: |
| set | `Mathlib.Data.Set.Accumulate` | 0 | 0 |
| set | `Mathlib.Data.Set.Basic` | 242 | 1659 |
| set | `Mathlib.Data.Set.BoolIndicator` | 6 | 76 |
| set | `Mathlib.Data.Set.BooleanAlgebra` | 0 | 0 |
| set | `Mathlib.Data.Set.Card` | 231 | 5960 |
| set | `Mathlib.Data.Set.Card.Arithmetic` | 19 | 580 |
| set | `Mathlib.Data.Set.CoeSort` | 1 | 2 |
| set | `Mathlib.Data.Set.Constructions` | 5 | 236 |
| set | `Mathlib.Data.Set.Countable` | 51 | 907 |
| set | `Mathlib.Data.Set.Defs` | 1 | 12 |
| set | `Mathlib.Data.Set.Disjoint` | 28 | 98 |
| set | `Mathlib.Data.Set.Dissipate` | 0 | 0 |
| set | `Mathlib.Data.Set.Enumerate` | 4 | 310 |
| set | `Mathlib.Data.Set.Equitable` | 11 | 402 |
| set | `Mathlib.Data.Set.Finite.Basic` | 134 | 1799 |
| set | `Mathlib.Data.Set.Finite.Lattice` | 46 | 1500 |
| set | `Mathlib.Data.Set.Finite.Lemmas` | 9 | 322 |
| set | `Mathlib.Data.Set.Finite.List` | 3 | 36 |
| set | `Mathlib.Data.Set.Finite.Monad` | 4 | 13 |
| set | `Mathlib.Data.Set.Finite.Powerset` | 2 | 46 |
| set | `Mathlib.Data.Set.Finite.Range` | 3 | 69 |
| set | `Mathlib.Data.Set.FiniteExhaustion` | 7 | 53 |
| set | `Mathlib.Data.Set.Function` | 289 | 5136 |
| set | `Mathlib.Data.Set.Functor` | 20 | 223 |
| set | `Mathlib.Data.Set.Image` | 296 | 3681 |
| set | `Mathlib.Data.Set.Inclusion` | 14 | 56 |
| set | `Mathlib.Data.Set.Insert` | 97 | 575 |
| set | `Mathlib.Data.Set.Lattice` | 330 | 2483 |
| set | `Mathlib.Data.Set.Lattice.Image` | 117 | 1721 |
| set | `Mathlib.Data.Set.List` | 6 | 267 |
| set | `Mathlib.Data.Set.MemPartition` | 11 | 480 |
| set | `Mathlib.Data.Set.Monotone` | 31 | 492 |
| set | `Mathlib.Data.Set.MulAntidiagonal` | 11 | 363 |
| set | `Mathlib.Data.Set.NAry` | 67 | 851 |
| set | `Mathlib.Data.Set.Notation` | 0 | 0 |
| set | `Mathlib.Data.Set.Operations` | 42 | 212 |
| set | `Mathlib.Data.Set.Opposite` | 10 | 54 |
| set | `Mathlib.Data.Set.Order` | 17 | 134 |
| set | `Mathlib.Data.Set.Pairwise.Basic` | 74 | 1552 |
| set | `Mathlib.Data.Set.Pairwise.Chain` | 4 | 10 |
| set | `Mathlib.Data.Set.Pairwise.Lattice` | 17 | 776 |
| set | `Mathlib.Data.Set.Pairwise.List` | 2 | 76 |
| set | `Mathlib.Data.Set.Piecewise` | 32 | 533 |
| set | `Mathlib.Data.Set.Pointwise.Support` | 4 | 46 |
| set | `Mathlib.Data.Set.PowersetCard` | 33 | 501 |
| set | `Mathlib.Data.Set.Prod` | 198 | 3190 |
| set | `Mathlib.Data.Set.Restrict` | 51 | 704 |
| set | `Mathlib.Data.Set.SMulAntidiagonal` | 9 | 404 |
| set | `Mathlib.Data.Set.Semiring` | 21 | 42 |
| set | `Mathlib.Data.Set.Sigma` | 55 | 500 |
| set | `Mathlib.Data.Set.Subset` | 25 | 184 |
| set | `Mathlib.Data.Set.Subsingleton` | 75 | 1102 |
| set | `Mathlib.Data.Set.Sups` | 78 | 416 |
| set | `Mathlib.Data.Set.SymmDiff` | 14 | 54 |
| set | `Mathlib.Data.Set.UnionLift` | 10 | 428 |
| logic | `Mathlib.Logic.Basic` | 211 | 2437 |
| logic | `Mathlib.Logic.Denumerable` | 22 | 928 |
| logic | `Mathlib.Logic.Embedding.Basic` | 45 | 232 |
| logic | `Mathlib.Logic.Embedding.Set` | 10 | 74 |
| logic | `Mathlib.Logic.Encodable.Basic` | 53 | 468 |
| logic | `Mathlib.Logic.Encodable.Lattice` | 4 | 118 |
| logic | `Mathlib.Logic.Encodable.Pi` | 0 | 0 |
| logic | `Mathlib.Logic.Equiv.Array` | 0 | 0 |
| logic | `Mathlib.Logic.Equiv.Basic` | 102 | 676 |
| logic | `Mathlib.Logic.Equiv.Bool` | 7 | 22 |
| logic | `Mathlib.Logic.Equiv.Defs` | 141 | 691 |
| logic | `Mathlib.Logic.Equiv.Embedding` | 0 | 0 |
| logic | `Mathlib.Logic.Equiv.Fin.Basic` | 54 | 376 |
| logic | `Mathlib.Logic.Equiv.Fin.Rotate` | 19 | 374 |
| logic | `Mathlib.Logic.Equiv.Finset` | 10 | 178 |
| logic | `Mathlib.Logic.Equiv.Fintype` | 12 | 262 |
| logic | `Mathlib.Logic.Equiv.Functor` | 6 | 30 |
| logic | `Mathlib.Logic.Equiv.List` | 9 | 235 |
| logic | `Mathlib.Logic.Equiv.Multiset` | 5 | 128 |
| logic | `Mathlib.Logic.Equiv.Nat` | 1 | 10 |
| logic | `Mathlib.Logic.Equiv.Option` | 30 | 318 |
| logic | `Mathlib.Logic.Equiv.Pairwise` | 2 | 12 |
| logic | `Mathlib.Logic.Equiv.PartialEquiv` | 144 | 1385 |
| logic | `Mathlib.Logic.Equiv.Prod` | 42 | 142 |
| logic | `Mathlib.Logic.Equiv.Set` | 64 | 440 |
| logic | `Mathlib.Logic.Equiv.Sum` | 27 | 80 |
| logic | `Mathlib.Logic.ExistsUnique` | 18 | 301 |
| logic | `Mathlib.Logic.Function.Basic` | 207 | 3288 |
| logic | `Mathlib.Logic.Function.Coequalizer` | 3 | 11 |
| logic | `Mathlib.Logic.Function.CompTypeclasses` | 3 | 26 |
| logic | `Mathlib.Logic.Function.Conjugate` | 27 | 257 |
| logic | `Mathlib.Logic.Function.Defs` | 42 | 149 |
| logic | `Mathlib.Logic.Function.DependsOn` | 7 | 82 |
| logic | `Mathlib.Logic.Function.FiberPartition` | 8 | 112 |
| logic | `Mathlib.Logic.Function.FromTypes` | 7 | 19 |
| logic | `Mathlib.Logic.Function.Iterate` | 40 | 574 |
| logic | `Mathlib.Logic.Function.OfArity` | 6 | 33 |
| logic | `Mathlib.Logic.Function.ULift` | 4 | 62 |
| logic | `Mathlib.Logic.Godel.GodelBetaFunction` | 2 | 137 |
| logic | `Mathlib.Logic.Hydra` | 19 | 725 |
| logic | `Mathlib.Logic.IsEmpty` | 0 | 0 |
| logic | `Mathlib.Logic.IsEmpty.Basic` | 30 | 332 |
| logic | `Mathlib.Logic.IsEmpty.Defs` | 7 | 64 |
| logic | `Mathlib.Logic.Lemmas` | 13 | 114 |
| logic | `Mathlib.Logic.Nonempty` | 22 | 537 |
| logic | `Mathlib.Logic.Nontrivial.Basic` | 6 | 116 |
| logic | `Mathlib.Logic.Nontrivial.Defs` | 18 | 357 |
| logic | `Mathlib.Logic.OpClass` | 1 | 16 |
| logic | `Mathlib.Logic.Pairwise` | 16 | 271 |
| logic | `Mathlib.Logic.Relation` | 130 | 2621 |
| logic | `Mathlib.Logic.Relator` | 22 | 472 |
| logic | `Mathlib.Logic.Small.Basic` | 3 | 71 |
| logic | `Mathlib.Logic.Small.Defs` | 9 | 169 |
| logic | `Mathlib.Logic.Small.List` | 0 | 0 |
| logic | `Mathlib.Logic.Small.Set` | 8 | 46 |
| logic | `Mathlib.Logic.Unique` | 21 | 362 |
| logic | `Mathlib.Logic.UnivLE` | 4 | 58 |
