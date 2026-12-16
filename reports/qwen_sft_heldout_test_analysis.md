# Qwen2.5-Coder-3B held-out test analysis

## Scope

This analysis covers all 18,512 examples in the untouched test split. The split
contains 951 proof parents; every snapshot from a proof was assigned to the
same split before training. The test set contains 14,477 ordinary Mathlib
snapshots and 4,035 ReProver-generated snapshots.

The predictions file has SHA-256
`169434d0f993165d2ad821d7410258f5f2be9b5279e560ebdfd4bc186091ecc6`.
Character similarity is intentionally omitted because its previous algorithm
was computationally disproportionate and added little interpretive value.

## Overall results

| Measure | Count | Rate |
|---|---:|---:|
| Exact full Infoview | 8,632 | 46.63% |
| Exact goal blocks | 11,260 | 60.83% |
| Correct goals/no-goals state | 17,359 | 93.77% |
| Exact diagnostic blocks | 9,441 | 51.00% |
| Exact diagnostic severity sequence | 15,001 | 81.03% |
| Valid output format | 18,458 | 99.71% |

The 54 invalid outputs are exactly the 54 generations that reached the
2,048-token generation limit. Thus the model almost always emits the required
format; the observed format failures are long, unfinished generations rather
than ordinary malformed answers.

## What the headline accuracy hides

| Reference state | Examples | Exact Infoview | Exact goals | Correct goal state |
|---|---:|---:|---:|---:|
| One or more active goals | 9,978 | 27.42% | 33.04% | 94.22% |
| No active goals | 8,534 | 69.09% | 93.31% | 93.25% |

The model is much better at recognizing a completed or recovered no-goal state
than at reconstructing the content of an active goal. Consequently, the 60.83%
overall exact-goal figure should not be read as 60.83% exact accuracy on active
mathematical goals; that narrower figure is 33.04%.

The goals/no-goals classification is meaningful because both states are common
in the test set. In contrast, every reference in this test set contains at
least one diagnostic, largely because prefixes are evaluated at end of file.
Therefore the 99.79% diagnostics/no-diagnostics classification is nearly
uninformative. Exact diagnostic accuracy, 51.00%, is the useful diagnostic
measure.

## Error taxonomy

| Mutually exclusive outcome | Count | Rate |
|---|---:|---:|
| Exact | 8,632 | 46.63% |
| Formatting only | 9 | 0.05% |
| Invalid or generation-limit truncation | 54 | 0.29% |
| Goals exact, diagnostics differ | 2,608 | 14.09% |
| Diagnostics exact, goals differ | 708 | 3.82% |
| Wrong goals/no-goals state | 1,147 | 6.20% |
| Wrong number of goals | 401 | 2.17% |
| Wrong goal content | 4,953 | 26.76% |

Among non-exact active-goal predictions with the correct number of goals:

| Difference | Count |
|---|---:|
| Local context matches, target differs | 2,510 |
| Target and local context both differ | 2,066 |
| Target matches, local context differs | 1,089 |
| Active goals match after whitespace normalization | 568 |

The largest identifiable active-goal failure mode preserves the variables and
hypotheses but predicts the wrong target. This suggests that tracking how the
current command transforms the target is harder than retaining the surrounding
local context.

## Ordinary Mathlib versus ReProver data

| Source | Examples | Exact Infoview | Exact goals | Correct goal state | Exact diagnostics |
|---|---:|---:|---:|---:|---:|
| Ordinary Mathlib snapshots | 14,477 | 51.31% | 63.00% | 95.16% | 56.12% |
| ReProver-generated snapshots | 4,035 | 29.84% | 53.01% | 88.80% | 32.61% |

ReProver examples are clearly harder, especially for diagnostics. This may be
because failed generated tactics create less regular and more varied states,
but the present analysis establishes the gap rather than its cause.

## Number of active goals

| Reference goal count | Examples | Exact Infoview | Correct goals/no-goals state |
|---|---:|---:|---:|
| 0 | 8,534 | 69.09% | 93.25% |
| 1 | 9,011 | 28.33% | 94.22% |
| 2 | 788 | 22.59% | 94.54% |
| 3 | 91 | 2.20% | 94.51% |
| 4 or more | 88 | 3.41% | 90.91% |

The model usually knows that goals remain even in multi-goal states, but it
rarely reconstructs all of those goals exactly.

## Length and complexity

Input length quartiles, measured in characters:

| Input-length group | Examples | Exact Infoview | Correct goal state |
|---|---:|---:|---:|
| At most 411 characters | 4,629 | 64.44% | 95.23% |
| 412--517 characters | 4,667 | 53.07% | 94.64% |
| 518--670 characters | 4,594 | 41.55% | 93.08% |
| More than 670 characters | 4,622 | 27.33% | 92.12% |

Reference Infoview length quartiles:

| Reference-length group | Examples | Exact Infoview | Correct goal state |
|---|---:|---:|---:|
| At most 245 characters | 4,643 | 83.72% | 91.64% |
| 246--385 characters | 4,631 | 57.29% | 95.53% |
| 386--581 characters | 4,622 | 31.16% | 94.53% |
| More than 581 characters | 4,616 | 14.12% | 93.39% |

Exact reconstruction degrades strongly with both input and output length. These
are correlations rather than isolated causal effects: longer outputs also tend
to contain more goals, hypotheses, and diagnostics.

## Conclusions

The trained model learned a genuine and generalizable approximation of Lean's
state transition behavior. Its 46.63% exact test result closely matches the
46.50% validation result, while the pretrained model achieved 0% exact match on
the fixed validation sample. It is particularly reliable at recognizing the
broad state of the proof and at producing the required output syntax.

The main remaining challenge is exact reconstruction of rich active-goal
states. Performance is substantially weaker on ReProver failures, multi-goal
states, and long Infoview outputs. These groups are natural targets for later
dataset refinement, model scaling, and interpretability experiments.

The 18,512 snapshots are not 18,512 independent theorems: related snapshots
from one proof remain correlated, although their proof parent is fully held out
from training. Any later statistical uncertainty analysis should therefore
operate at the proof-parent level rather than treating snapshots as independent.
