# ReProver tactic-outcome audit

This is a non-destructive audit of previously Lean-checked ReProver proposals. Its four-way labels are preliminary analysis metadata; they are not model-facing training targets.

## Overall result

- Checkpoints: 8,588
- Proposals: 42,940
- Parent proofs: 4,601
- Labeled proposals: 42,940
- Audit integrity: **passed**

| Outcome | Count | Share |
|---|---:|---:|
| `error` | 27,889 | 64.9% |
| `unchanged` | 231 | 0.5% |
| `changed_open` | 12,252 | 28.5% |
| `closed` | 2,568 | 6.0% |

`error` combines invalid syntax, unknown names/tactics, and recognized tactic failures. The original subtype and diagnostic remain available in the ReProver result.

## Splits

| Split | Records | Error | Unchanged | Changed/open | Closed |
|---|---:|---:|---:|---:|---:|
| train | 34,670 | 22,394 | 185 | 10,034 | 2,057 |
| validation | 4,035 | 2,691 | 23 | 1,095 | 226 |
| test | 4,235 | 2,804 | 23 | 1,123 | 285 |

## Candidate insertion locations

A ReProver completion is only a clean next-tactic example when it is inserted at a tactic boundary. Inline checkpoints are ambiguous: the proposed text can become an argument or pattern of the preceding tactic instead of a new tactic.

| Location | Records | Error | Unchanged | Changed/open | Closed | Unlabeled |
|---|---:|---:|---:|---:|---:|---:|
| `after_by` | 20,025 | 11,325 | 119 | 7,228 | 1,353 | 0 |
| `line_break` | 10,415 | 6,437 | 34 | 3,181 | 763 | 0 |
| `inline` | 12,500 | 10,127 | 78 | 1,843 | 452 | 0 |

## Unchanged-state caveat

The saved checkpoint and attempted state were produced by two Lean pretty-printing paths. The audit therefore compares structured goals after removing unstable metavariable numbers and whitespace, and treats Unicode `↦` and ASCII `=>` as the same lambda notation.

- Accepted open-state attempts: 12,483
- Equal without the printer alias: 218
- Equal after printer normalization: 231
- Equality requiring the printer alias: 13

Before these become a final transition dataset, the unchanged examples should be rechecked through one consistent Lean path. This audit is designed to determine their scale, not to certify them as final labels.

## Error subtypes

| ReProver category | Count |
|---|---:|
| `invalid_syntax` | 5,689 |
| `recognized_tactic_failure` | 12,963 |
| `unknown_name_or_tactic` | 9,237 |

## Most common tactics among provisional unchanged examples

| Tactic | Count |
|---|---:|
| `simp` | 49 |
| `push_cast` | 28 |
| `swap` | 20 |
| `norm_cast` | 12 |
| `rfl` | 11 |
| `congr` | 9 |
| `rw [Nat.mul_comm, Nat.mul_comm]` | 5 |
| `push_cast at hb` | 4 |
| `rw [← Nat.modEq_zero_iff_dvd, Nat.modEq_zero_iff_dvd]` | 4 |
| `rw [← image_univ, image_univ]` | 4 |
| `rw [Nat.add_comm, Nat.add_comm]` | 3 |
| `rw [dist_comm, dist_comm]` | 3 |
| `rw [inter_comm, inter_comm]` | 3 |
| `rw [← Finset.coe_ssubset, Finset.coe_ssubset]` | 3 |
| `rw [← coe_ssubset, coe_ssubset]` | 3 |
| `cases b` | 2 |
| `cases x` | 2 |
| `congr 1` | 2 |
| `funext` | 2 |
| `push_cast at h_distrib` | 2 |

## Integrity checks

- Results per checkpoint: {'5': 8588}
- Unlabeled records: 0
- Issues: {'none': 0}

Compact audit records: `data/intermediate/tactic_outcome_audit/records.jsonl`

Readable samples: `reports/tactic_outcome_audit_samples.md`
