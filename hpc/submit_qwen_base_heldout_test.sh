#!/bin/bash

set -euo pipefail

PROJECT_DIR="${SCRATCH}/lean-infoview-data"
cd "${PROJECT_DIR}"

sample="data/intermediate/qwen_sft_heldout_test/sample.jsonl"
preparation="data/intermediate/qwen_sft_heldout_test/preparation.json"
part_00="data/intermediate/qwen_sft_heldout_test/shards/part-00.jsonl"
part_01="data/intermediate/qwen_sft_heldout_test/shards/part-01.jsonl"

test -f "${sample}"
test -f "${preparation}"
test -f "${part_00}"
test -f "${part_01}"
test "$(wc -l < "${sample}")" -eq 18512
test "$(wc -l < "${part_00}")" -eq 9255
test "$(wc -l < "${part_01}")" -eq 9257
test "$(sha256sum "${sample}" | cut -d' ' -f1)" = \
    "35b3861121dd71f8fa239e3045951d08d55fff1eb019d389d99758164c1878c8"
test "$(sha256sum "${part_00}" | cut -d' ' -f1)" = \
    "ede60f8b226dc7920b5b4f961b865080bcfe391c33c7b7f71f4a00213e8f58b9"
test "$(sha256sum "${part_01}" | cut -d' ' -f1)" = \
    "af033a6bdef369105219589a9be4b9707547c703ee72f17f51e93fe9102b5210"

array_job="$(sbatch --parsable hpc/qwen_base_heldout_test_array.sbatch)"
merge_job="$(
    sbatch --parsable \
        --dependency="afterok:${array_job}" \
        hpc/qwen_base_heldout_test_merge.sbatch
)"

echo "Base-model held-out generation array submitted: ${array_job}"
echo "Dependent merge and evaluation submitted: ${merge_job}"
echo "Monitor with: squeue -j ${array_job},${merge_job}"
