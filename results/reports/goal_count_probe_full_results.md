# Zero/one/multiple-goal linear probes

Balanced accuracy averages recall across the three goal-count classes. Chance is 33.3%.

| Representation | Base natural | SFT natural | Difference | Base matched | SFT matched | Difference |
|---|---:|---:|---:|---:|---:|---:|
| embedding | 33.3% | 33.3% | +0.0% | 33.3% | 33.3% | +0.0% |
| transformer_layer_1 | 68.9% | 70.1% | +1.2% | 67.8% | 68.7% | +0.9% |
| transformer_layer_2 | 71.5% | 71.9% | +0.4% | 69.4% | 71.2% | +1.9% |
| transformer_layer_3 | 71.7% | 72.5% | +0.8% | 70.5% | 71.6% | +1.1% |
| transformer_layer_4 | 71.5% | 73.2% | +1.7% | 69.9% | 72.0% | +2.0% |
| transformer_layer_5 | 71.2% | 73.7% | +2.6% | 69.7% | 72.4% | +2.7% |
| transformer_layer_6 | 71.1% | 73.6% | +2.6% | 70.5% | 72.4% | +2.0% |
| transformer_layer_7 | 69.9% | 75.5% | +5.6% | 68.6% | 74.4% | +5.8% |
| transformer_layer_8 | 69.4% | 75.3% | +5.9% | 68.2% | 74.2% | +6.0% |
| transformer_layer_9 | 68.6% | 76.8% | +8.2% | 66.9% | 75.9% | +9.0% |
| transformer_layer_10 | 69.3% | 76.4% | +7.1% | 68.4% | 74.6% | +6.2% |
| transformer_layer_11 | 69.9% | 76.1% | +6.1% | 68.5% | 73.5% | +5.1% |
| transformer_layer_12 | 69.6% | 77.2% | +7.5% | 68.1% | 75.8% | +7.7% |
| transformer_layer_13 | 68.3% | 76.0% | +7.8% | 66.7% | 74.0% | +7.2% |
| transformer_layer_14 | 69.5% | 78.3% | +8.8% | 68.2% | 76.8% | +8.6% |
| transformer_layer_15 | 70.3% | 79.4% | +9.1% | 69.1% | 77.7% | +8.6% |
| transformer_layer_16 | 69.9% | 79.3% | +9.4% | 68.2% | 77.9% | +9.7% |
| transformer_layer_17 | 70.1% | 82.3% | +12.2% | 68.9% | 81.7% | +12.9% |
| transformer_layer_18 | 70.4% | 83.4% | +13.0% | 68.3% | 82.6% | +14.3% |
| transformer_layer_19 | 70.6% | 83.4% | +12.8% | 69.7% | 82.6% | +12.9% |
| transformer_layer_20 | 71.0% | 83.0% | +12.1% | 69.3% | 82.6% | +13.3% |
| transformer_layer_21 | 69.4% | 84.5% | +15.1% | 68.2% | 84.3% | +16.1% |
| transformer_layer_22 | 69.3% | 85.6% | +16.3% | 67.5% | 85.1% | +17.6% |
| transformer_layer_23 | 69.4% | 85.0% | +15.7% | 67.4% | 84.9% | +17.5% |
| transformer_layer_24 | 69.7% | 85.6% | +15.9% | 67.7% | 85.7% | +18.1% |
| transformer_layer_25 | 69.7% | 87.3% | +17.6% | 68.1% | 86.9% | +18.8% |
| transformer_layer_26 | 68.6% | 87.4% | +18.8% | 67.2% | 87.0% | +19.8% |
| transformer_layer_27 | 69.6% | 87.9% | +18.3% | 67.7% | 88.2% | +20.5% |
| transformer_layer_28 | 69.1% | 87.8% | +18.7% | 68.2% | 87.9% | +19.6% |
| transformer_layer_29 | 69.4% | 88.2% | +18.8% | 69.0% | 88.0% | +19.0% |
| transformer_layer_30 | 69.4% | 88.2% | +18.8% | 68.3% | 88.1% | +19.7% |
| transformer_layer_31 | 69.3% | 88.0% | +18.7% | 68.3% | 87.7% | +19.4% |
| transformer_layer_32 | 69.3% | 88.6% | +19.3% | 68.4% | 88.3% | +19.9% |
| transformer_layer_33 | 67.8% | 88.0% | +20.2% | 67.3% | 87.9% | +20.6% |
| transformer_layer_34 | 65.7% | 87.9% | +22.1% | 65.4% | 87.6% | +22.2% |
| transformer_layer_35 | 65.0% | 88.1% | +23.1% | 64.7% | 87.6% | +22.8% |
| transformer_layer_36 | 65.1% | 87.9% | +22.9% | 65.0% | 87.5% | +22.5% |

Classifiers use class-balanced training, proof-level validation folds, a natural proof-disjoint test, and an exact length/source-matched three-class control test.

Random-control means near one-third chance: **True**.
