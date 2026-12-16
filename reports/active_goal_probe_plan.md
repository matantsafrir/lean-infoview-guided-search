# Active-goal probe experiment plan

> At which layers can a linear classifier predict whether active Lean goals remain, and how does this differ between the base and SFT models?

This plan was frozen before extracting model representations or training any probe.

## Main datasets

| Dataset | Examples | Proof parents | Active | No active goals |
|---|---:|---:|---:|---:|
| Validation development set | 17,549 | 951 | 9,096 | 8,453 |
| Natural test set | 18,512 | 951 | 9,978 | 8,534 |
| Exact-length-and-source-matched test | 14,022 | 924 | 7,011 | 7,011 |
| Pilot validation | 2,000 | 604 | 1,000 | 1,000 |
| Pilot test | 2,000 | 606 | 1,000 | 1,000 |

## Temporary validation folds

The folds are used only to select the linear classifier's regularization strength. After that choice, the final probe is trained on every validation example.

| Fold | Examples | Proof parents | Active | No active goals |
|---:|---:|---:|---:|---:|
| 0 | 3,508 | 190 | 1,817 | 1,691 |
| 1 | 3,509 | 190 | 1,818 | 1,691 |
| 2 | 3,513 | 191 | 1,822 | 1,691 |
| 3 | 3,512 | 190 | 1,824 | 1,688 |
| 4 | 3,507 | 190 | 1,815 | 1,692 |

All snapshots from one original proof receive the same fold.

## Matched control

The matched test set contains an equal active/no-goal example at every retained combination of exact prompt-token length and source type. It is used only as a control; the natural test remains the primary real-distribution evaluation.

- Exact length/source balance verified: **True**
- Matched-test retention: **75.7%**

## Pilot

The pilot uses exactly length-and-source-matched examples from both validation and test. It checks the extraction and probing pipeline before the full GPU run.

## Integrity checks

- Label/length joins: **passed**
- Validation/test parent overlap: **0**
- Parent assigned to multiple folds: **0**
- Test labels used while creating folds: **False**
