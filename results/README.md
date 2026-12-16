# Final experiment results

This directory preserves compact outputs from the experiments reported in the
final write-up. Paths below `results/` mirror their generated paths on the
compute system.

The tracked artifact includes readable reports and machine-readable summaries,
but excludes large prediction files, hidden-state arrays, training checkpoints,
and model weights. Those large files are not required to inspect the reported
metrics or rerun the analysis code.

Primary outputs:

- `reports/qwen_base_heldout_test.md`
- `reports/qwen_sft_heldout_test.md`
- `reports/goal_count_probe_full_results.md`
- `reports/goal_count_probe_full_analysis.md`
- `reports/transition_outcome_probe_results.md`
- `reports/guided_reprover_search_full.md`
- `reports/guided_reprover_search_pruning_full.md`
- `data/intermediate/guided_reprover_search_full/searches.jsonl`
- `data/intermediate/guided_reprover_search_pruning_full/searches.jsonl`

The two `searches.jsonl` files contain theorem-level policy traces used to
derive the proof-search tables in the report.
