# Dataset artifacts

The [v1.0.0 GitHub release](https://github.com/matantsafrir/lean-infoview-guided-search/releases/tag/v1.0.0)
distributes three compressed dataset artifacts. They are release assets rather
than ordinary Git objects so that cloning the source repository remains
lightweight.

## Raw Mathlib snapshots

[mathlib-code-infoview-snapshots-v1.tar.gz](https://github.com/matantsafrir/lean-infoview-guided-search/releases/download/v1.0.0/mathlib-code-infoview-snapshots-v1.tar.gz)
contains the 151,456 snapshots
extracted from 9,511 completed proofs in the fixed 281-file Mathlib scope. It
preserves the per-file canonical records, model-facing pairs, contexts,
declaration metadata, and extraction summaries.

## Final code--Infoview dataset

[code-infoview-dataset-v1.tar.gz](https://github.com/matantsafrir/lean-infoview-guided-search/releases/download/v1.0.0/code-infoview-dataset-v1.tar.gz)
contains the final 192,174 model-facing
examples and their proof-level metadata:

| Split | Examples |
|---|---:|
| Train | 156,113 |
| Validation | 17,549 |
| Test | 18,512 |

Each model-facing JSONL record has exactly two strings, `input` and `target`.
The accompanying index files contain identifiers, provenance, and split
metadata. The archive also includes the exclusions and integrity summary.

## Verified tactic transitions

[verified-tactic-transitions-v1.tar.gz](https://github.com/matantsafrir/lean-infoview-guided-search/releases/download/v1.0.0/verified-tactic-transitions-v1.tar.gz)
contains 20,615 ReProver candidate
tactics checked by Lean at 4,123 fixed proof locations. Each result records the
state before the tactic, the candidate tactic, Lean's resulting state, and one
of four outcome labels: `error`, `unchanged`, `changed_open`, or `closed`.

| Outcome | Examples |
|---|---:|
| Error | 11,977 |
| Unchanged | 110 |
| Changed/open | 7,190 |
| Closed | 1,338 |

## Integrity checks

| Release asset | Bytes | SHA-256 |
|---|---:|---|
| `mathlib-code-infoview-snapshots-v1.tar.gz` | 21,775,711 | `d235dd968434601cb3a4d3be6e9bcb19a3fe61fc72172d7140d6212d73504d7f` |
| `code-infoview-dataset-v1.tar.gz` | 11,106,543 | `397999c8888d8e34dd5abe90af91e14f3a7d14fcb26749b2e0432d0927d7b532` |
| `verified-tactic-transitions-v1.tar.gz` | 8,284,195 | `8b5b7d454dc9d9294b4ce6a152458c867538e3f840e4143a40c1c2be01cbaa81` |

The extraction scope is pinned by
[`manifests/elementary_discrete_math.json`](manifests/elementary_discrete_math.json)
and the Lean/Mathlib versions under [`lean/`](lean/). The datasets contain Lean
source excerpts derived from Mathlib; see Mathlib's
[Apache 2.0 license](https://github.com/leanprover-community/mathlib4/blob/master/LICENSE).
