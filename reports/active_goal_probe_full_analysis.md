# Full active-goal probe analysis

The intervals below resample entire proof parents rather than treating related snapshots from one proof as independent examples.

## Main findings

- Largest natural-test SFT gain: **transformer_layer_34**, +15.7% (95% interval +14.3% to +17.2%).
- Largest matched-test SFT gain: **transformer_layer_34**, +15.2% (95% interval +13.8% to +16.6%).
- Final layer, natural test: base **78.7%**, SFT **93.8%**.
- The natural and matched curves are closely aligned, so exact prompt length and source type do not explain the SFT advantage.
- Random-label control means remained close to chance.

## Interpretation

The active-goal label is already linearly readable from the base model. SFT progressively strengthens that readability in later layers. This supports an internal proof-state representation, but does not establish that the model causally relies on it or that it constitutes a complete Lean world model.

Bootstrap repetitions: **2,000**. Proof parents: **951**.
