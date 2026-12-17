# Final experiment results

This directory preserves compact machine-readable outputs from the experiments
reported in the final write-up.

The tracked artifact includes machine-readable summaries and the selected
layer-29 `(state + tactic)`-outcome classifier weights used during proof
search. It excludes large prediction files, theorem-level search traces,
hidden-state arrays, training checkpoints, and Qwen model weights.

Primary outputs:

- `data/intermediate/qwen_base_heldout_test/summary.json`
- `data/intermediate/qwen_sft_heldout_test/summary.json`
- `data/intermediate/goal_count_probe/probes/full/comparison.json`
- `data/intermediate/goal_count_probe/probes/full/layer_results.csv`
- `data/intermediate/transition_outcome_probe/probes/comparison.json`
- `data/intermediate/guided_reprover_search_full/summary.json`
- `data/intermediate/guided_reprover_search_pruning_full/summary.json`
- `data/intermediate/transition_outcome_probe/probes/sft/layer-29/probe.npz`
