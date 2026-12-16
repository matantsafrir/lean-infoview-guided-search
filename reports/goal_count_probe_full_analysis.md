# Full goal-count probe analysis

The intervals resample complete proof parents, preserving all related snapshots from each sampled proof.

## Main findings

- Largest natural-test SFT gain: **transformer_layer_35**, +23.1% (95% interval +20.5% to +25.5%).
- Largest matched-test SFT gain: **transformer_layer_35**, +22.8% (95% interval +20.2% to +25.5%).
- Final layer, natural test: base **65.1%**, SFT **87.9%**.
- Natural and exact length/source-matched results are closely aligned.
- Random-label control means remained close to 33.3% chance.

The probe shows that goal-count information becomes substantially more linearly readable in later SFT representations. It does not alone show that the model causally uses this information.

Bootstrap repetitions: **2,000**. Proof parents: **951**.
