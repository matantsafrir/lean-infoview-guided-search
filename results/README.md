# Final experiment results

This directory preserves compact outputs from the experiments reported in the
final write-up. Paths below `results/` mirror their generated paths on the
compute system.

The tracked artifact includes readable reports, machine-readable summaries,
and the selected layer-29 `(state + tactic)`-outcome classifier weights used
during proof search. It excludes large prediction files, theorem-level search
traces, hidden-state arrays, training checkpoints, and Qwen model weights.

Primary outputs:

- `reports/qwen_base_heldout_test.md`
- `reports/qwen_sft_heldout_test.md`
- `reports/goal_count_probe_full_results.md`
- `reports/goal_count_probe_full_analysis.md`
- `reports/transition_outcome_probe_results.md`
- `reports/guided_reprover_search_full.md`
- `reports/guided_reprover_search_pruning_full.md`
- `data/intermediate/guided_reprover_search_full/summary.json`
- `data/intermediate/guided_reprover_search_pruning_full/summary.json`
- `data/intermediate/transition_outcome_probe/probes/sft/layer-29/probe.npz`
