# Four-way Lean transition-outcome linear probes

The classifier distinguishes `error`, `unchanged`, `changed_open`, and `closed` from attempted Lean code. Balanced-accuracy chance is 25%.

| Representation | Base | SFT | SFT - base |
|---|---:|---:|---:|
| embedding | 25.0% | 25.0% | +0.0% |
| transformer_layer_1 | 70.5% | 67.7% | -2.8% |
| transformer_layer_2 | 69.3% | 73.2% | +3.9% |
| transformer_layer_3 | 73.6% | 69.8% | -3.9% |
| transformer_layer_4 | 70.0% | 69.9% | -0.0% |
| transformer_layer_5 | 70.7% | 70.6% | -0.1% |
| transformer_layer_6 | 70.3% | 72.7% | +2.4% |
| transformer_layer_7 | 72.7% | 74.0% | +1.3% |
| transformer_layer_8 | 71.9% | 74.7% | +2.8% |
| transformer_layer_9 | 72.7% | 78.8% | +6.1% |
| transformer_layer_10 | 73.1% | 78.7% | +5.6% |
| transformer_layer_11 | 76.4% | 83.0% | +6.7% |
| transformer_layer_12 | 75.7% | 82.4% | +6.7% |
| transformer_layer_13 | 71.0% | 78.3% | +7.2% |
| transformer_layer_14 | 66.8% | 82.5% | +15.7% |
| transformer_layer_15 | 65.4% | 78.4% | +13.0% |
| transformer_layer_16 | 67.7% | 78.6% | +11.0% |
| transformer_layer_17 | 68.8% | 73.5% | +4.7% |
| transformer_layer_18 | 67.5% | 73.3% | +5.8% |
| transformer_layer_19 | 70.1% | 75.6% | +5.5% |
| transformer_layer_20 | 69.9% | 74.5% | +4.6% |
| transformer_layer_21 | 68.9% | 76.0% | +7.1% |
| transformer_layer_22 | 61.3% | 76.1% | +14.8% |
| transformer_layer_23 | 69.8% | 80.5% | +10.7% |
| transformer_layer_24 | 64.6% | 81.1% | +16.5% |
| transformer_layer_25 | 65.8% | 80.7% | +14.8% |
| transformer_layer_26 | 67.2% | 78.0% | +10.8% |
| transformer_layer_27 | 71.9% | 76.3% | +4.4% |
| transformer_layer_28 | 68.6% | 77.9% | +9.3% |
| transformer_layer_29 | 63.8% | 73.4% | +9.7% |
| transformer_layer_30 | 62.8% | 78.4% | +15.6% |
| transformer_layer_31 | 62.4% | 76.4% | +14.0% |
| transformer_layer_32 | 63.2% | 75.6% | +12.4% |
| transformer_layer_33 | 60.6% | 76.1% | +15.6% |
| transformer_layer_34 | 56.1% | 76.3% | +20.3% |
| transformer_layer_35 | 60.4% | 76.8% | +16.4% |
| transformer_layer_36 | 59.8% | 76.2% | +16.4% |

Largest SFT gain: **transformer_layer_34** (+20.3%).
Best SFT balanced accuracy: **transformer_layer_11** (83.0%).

## Per-class recall at the best SFT layer

| Outcome | Base | SFT | Test examples |
|---|---:|---:|---:|
| error | 68.1% | 70.0% | 1,127 |
| unchanged | 83.3% | 100.0% | 6 |
| changed_open | 67.8% | 72.5% | 662 |
| closed | 86.2% | 89.7% | 145 |

## Interpretation safeguards

- The language models were frozen.
- Base and SFT classifiers used identical attempted code and labels.
- Hyperparameters were selected on validation data; test data was used only for final evaluation.
- Class-weighted training retained every natural transition.
- Random-control means near 25% chance: **True**.

## Limitation

The test set has only **6** unchanged transitions. Unchanged recall can therefore swing sharply with one example and should not be treated as a stable estimate.
