# Active-goal linear probe pilot

> At which layers can a linear classifier predict whether active Lean goals remain, and how does this differ between the base and SFT models?

This is a pilot on 2,000 validation and 2,000 test examples. The test examples are exactly matched by prompt length and source type across the two labels.

Balanced accuracy is the average accuracy on active-goal and no-goal examples. Chance is 50%.

| Representation | Base | SFT | SFT − base | Base random controls | SFT random controls |
|---|---:|---:|---:|---:|---:|
| embedding | 50.0% | 50.0% | +0.0% | 50.0% [50.0%, 50.0%] | 50.0% [50.0%, 50.0%] |
| transformer_layer_1 | 78.0% | 78.0% | +0.0% | 49.7% [46.4%, 53.4%] | 49.2% [45.8%, 53.1%] |
| transformer_layer_9 | 76.6% | 81.7% | +5.1% | 50.0% [47.0%, 52.7%] | 49.1% [42.7%, 52.0%] |
| transformer_layer_18 | 80.0% | 87.5% | +7.5% | 50.6% [48.5%, 52.6%] | 49.7% [44.6%, 52.8%] |
| transformer_layer_27 | 79.1% | 91.8% | +12.8% | 50.0% [46.7%, 53.2%] | 49.8% [44.9%, 54.9%] |
| transformer_layer_36 | 76.0% | 93.8% | +17.8% | 49.3% [44.5%, 53.1%] | 50.1% [45.8%, 57.4%] |

## Experimental safeguards

- The language models were frozen.
- Regularization was selected only with proof-level validation folds.
- The test set did not influence regularization selection.
- Base and SFT probes used identical examples and procedures.
- Twenty decorrelated random-label fits provide a chance-level control distribution for every representation.
- Every random-control mean is within three percentage points of chance: **True**

This pilot establishes whether the approach works. It does not yet replace the planned full 37-representation experiment on all validation and test examples.
