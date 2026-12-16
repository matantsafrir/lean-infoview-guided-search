# Active-goal linear probe: full experiment

> At which layers can a linear classifier predict whether active Lean goals remain, and how does this differ between the base and SFT models?

Each classifier was trained on every validation example after choosing its regularization strength with proof-level validation folds. The natural test is the primary result. The matched test controls exactly for prompt-token length and data source.

Balanced accuracy averages accuracy on active-goal and no-goal examples. Chance is 50%.

| Representation | Base natural | SFT natural | Difference | Base matched | SFT matched | Difference |
|---|---:|---:|---:|---:|---:|---:|
| embedding | 50.0% | 50.0% | +0.0% | 50.0% | 50.0% | +0.0% |
| transformer_layer_1 | 78.2% | 78.6% | +0.4% | 77.9% | 78.5% | +0.7% |
| transformer_layer_2 | 80.2% | 80.4% | +0.2% | 80.1% | 80.0% | -0.1% |
| transformer_layer_3 | 80.7% | 81.8% | +1.1% | 80.8% | 81.9% | +1.1% |
| transformer_layer_4 | 80.6% | 82.4% | +1.8% | 80.3% | 82.4% | +2.2% |
| transformer_layer_5 | 80.0% | 82.6% | +2.6% | 79.7% | 82.6% | +2.9% |
| transformer_layer_6 | 80.3% | 82.9% | +2.7% | 80.3% | 82.9% | +2.6% |
| transformer_layer_7 | 79.5% | 84.4% | +4.9% | 79.7% | 84.4% | +4.7% |
| transformer_layer_8 | 78.4% | 84.6% | +6.2% | 79.1% | 84.6% | +5.6% |
| transformer_layer_9 | 79.4% | 85.4% | +6.0% | 79.5% | 85.3% | +5.8% |
| transformer_layer_10 | 80.6% | 85.3% | +4.8% | 80.9% | 85.4% | +4.5% |
| transformer_layer_11 | 81.6% | 86.0% | +4.4% | 81.9% | 85.9% | +4.0% |
| transformer_layer_12 | 81.2% | 86.1% | +4.9% | 81.0% | 86.1% | +5.1% |
| transformer_layer_13 | 80.0% | 86.2% | +6.2% | 79.9% | 86.2% | +6.3% |
| transformer_layer_14 | 80.7% | 86.4% | +5.7% | 80.9% | 86.3% | +5.3% |
| transformer_layer_15 | 81.3% | 87.2% | +5.9% | 81.4% | 87.1% | +5.7% |
| transformer_layer_16 | 81.4% | 88.1% | +6.7% | 81.3% | 88.1% | +6.8% |
| transformer_layer_17 | 81.3% | 89.5% | +8.2% | 81.2% | 89.5% | +8.3% |
| transformer_layer_18 | 81.2% | 89.6% | +8.4% | 81.0% | 89.5% | +8.5% |
| transformer_layer_19 | 81.9% | 90.1% | +8.2% | 81.4% | 89.9% | +8.4% |
| transformer_layer_20 | 80.9% | 89.6% | +8.8% | 80.5% | 89.6% | +9.1% |
| transformer_layer_21 | 80.7% | 90.3% | +9.7% | 80.6% | 90.3% | +9.7% |
| transformer_layer_22 | 80.8% | 91.4% | +10.6% | 80.5% | 91.3% | +10.8% |
| transformer_layer_23 | 80.6% | 91.4% | +10.9% | 80.5% | 91.4% | +10.9% |
| transformer_layer_24 | 80.8% | 91.7% | +10.9% | 80.6% | 91.6% | +11.0% |
| transformer_layer_25 | 81.2% | 92.1% | +11.0% | 81.1% | 92.0% | +10.9% |
| transformer_layer_26 | 81.1% | 92.2% | +11.1% | 81.2% | 92.1% | +10.9% |
| transformer_layer_27 | 81.1% | 92.6% | +11.5% | 81.1% | 92.5% | +11.4% |
| transformer_layer_28 | 81.0% | 92.7% | +11.6% | 80.9% | 92.6% | +11.7% |
| transformer_layer_29 | 80.6% | 93.1% | +12.5% | 80.7% | 92.9% | +12.2% |
| transformer_layer_30 | 80.6% | 93.3% | +12.7% | 80.9% | 93.2% | +12.3% |
| transformer_layer_31 | 80.1% | 93.2% | +13.1% | 80.3% | 93.2% | +12.9% |
| transformer_layer_32 | 80.7% | 93.7% | +13.0% | 80.6% | 93.7% | +13.1% |
| transformer_layer_33 | 79.9% | 93.8% | +13.8% | 80.0% | 93.6% | +13.6% |
| transformer_layer_34 | 78.2% | 93.9% | +15.7% | 78.6% | 93.8% | +15.2% |
| transformer_layer_35 | 78.5% | 93.9% | +15.5% | 78.8% | 93.8% | +14.9% |
| transformer_layer_36 | 78.7% | 93.8% | +15.1% | 78.9% | 93.7% | +14.8% |

## Safeguards

- The language models remained frozen.
- Base and SFT classifiers used identical examples and procedures.
- All snapshots from one proof stayed in the same validation fold.
- Neither test set influenced classifier selection.
- Twenty decorrelated random-label classifiers were trained for every representation.
- Every matched-test random-control mean is within three percentage points of chance: **True**

A successful linear probe shows that the information is linearly readable from a representation. It does not by itself show that the model causally uses that information.
