# Learning Lean Feedback for Proof-Search Guidance

This repository contains the artifact for the final project *Can a Small Model
Learn Lean Feedback for Proof Search?* The project asks:

> Can a small model learn useful representations of Lean feedback, and can
> those representations improve proof search?

The project is a proof of concept. It fine-tunes Qwen2.5-Coder-3B to predict
Lean Infoview feedback, trains linear classifiers on the model's internal
representations, and uses a classifier to guide a controlled search built with
ReProver's tactic generator.

The [final report](writeup/final_project.pdf) describes the methods, results,
limitations, and proposed future work.

## Approach

The final pipeline:

1. constructs a 192,174-example dataset of partial Lean code paired with
   Infoview feedback;
2. fine-tunes Qwen2.5-Coder-3B to predict that feedback;
3. tests whether the number of remaining goals can be classified from the
   base and fine-tuned models' internal representations;
4. constructs 20,615 verified examples of proposed tactics and their Lean
   outcomes;
5. trains a `(state + tactic)`-outcome classifier; and
6. uses that classifier to reorder candidates and prune predicted dead ends in
   a controlled proof search.

## Main findings

- The fine-tuned model produced valid Infoview output for **99.71%** of the
  held-out examples and correctly identified whether goals remained for
  **93.77%**.
- On the zero/one/multiple-goal probe, the best balanced accuracy increased
  from **71.7%** for the base model to **88.6%** after fine-tuning.
- At a budget of five Lean calls per theorem, classifier-based reordering
  proved **85** theorems, compared with **68** for ordinary search, a **25%**
  improvement.
- Reordering and pruning proved **83** theorems at that budget while using
  **25.8% fewer** Lean calls than ordinary search.
- The advantage decreased as the budget grew. At 50 calls, guidance did not
  improve the number of theorems proved, and imperfect pruning sometimes
  abandoned useful branches.

These results provide evidence that learned representations of Lean feedback
can help allocate a limited verification budget, while also identifying clear
limitations for future work.

## Repository contents

- [`writeup/`](writeup/): LaTeX source, figures, and compiled final report.
- [`results/`](results/): final reports, summaries, search traces, and the
  selected outcome-classifier weights.
- [`DATASETS.md`](DATASETS.md): released datasets, schemas, counts, and
  checksums.
- [`src/infoview_data/`](src/infoview_data/): dataset construction,
  evaluation, probing, transition labeling, and guided-search code.
- [`lean/`](lean/): Lean extraction utilities and the pinned Lean/Mathlib
  environment.
- [`hpc/`](hpc/): scripts used to launch the full experiments.
- [`tests/`](tests/): Python tests.

## Datasets and artifacts

The [v1.0.0 release](https://github.com/matantsafrir/lean-infoview-guided-search/releases/tag/v1.0.0)
contains three dataset archives:

- 151,456 raw code--Infoview snapshots extracted from Mathlib;
- the final 192,174-example code--Infoview dataset; and
- 20,615 verified `(state + tactic)` transitions.

Detailed descriptions and checksums are in [`DATASETS.md`](DATASETS.md).
Compact outputs for every reported experiment are described in
[`results/README.md`](results/README.md). The selected layer-29 outcome
classifier is included in the repository. Large hidden-state arrays, build
caches, and the approximately 13 GB fine-tuned Qwen checkpoint are not
included.

## Local setup

Python 3.11 or later is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest
```

The Lean utilities use the toolchain pinned in [`lean/`](lean/). To fetch its
dependencies and build it:

```bash
cd lean
lake update
lake exe cache get
lake build
```

## Reproducing the full experiments

The complete runs require the released datasets, substantial storage, and GPU
compute. The exact launch scripts used for the project are preserved under
[`hpc/`](hpc/). In particular:

- [`submit_qwen_sft_heldout_test.sh`](hpc/submit_qwen_sft_heldout_test.sh)
  evaluates the fine-tuned Infoview predictor;
- [`submit_goal_count_probe.sh`](hpc/submit_goal_count_probe.sh) runs the
  proof-state probe;
- [`submit_transition_outcome_probe.sh`](hpc/submit_transition_outcome_probe.sh)
  trains the four-way outcome classifiers; and
- [`submit_guided_search_pruning_full.sh`](hpc/submit_guided_search_pruning_full.sh)
  runs the final three-policy search comparison.

These scripts reflect the NYU Torch environment used for the project and may
require path and scheduler changes elsewhere. The final numerical outputs are
included under [`results/`](results/) so that the reported findings can be
inspected without rerunning the computationally expensive stages.
