# Learning Lean Feedback for Proof-Search Guidance

This repository contains the artifact for the final project *Can a Small Model
Learn Lean Feedback for Proof Search?* The project asks whether a small language
model can learn useful representations of Lean Infoview feedback and whether
those representations can guide proof search under a limited Lean-call budget.

The reported pipeline:

1. constructs a 192,174-example dataset of partial Lean code paired with
   Infoview feedback;
2. fine-tunes Qwen2.5-Coder-3B to predict that feedback;
3. trains linear probes on frozen base-model and fine-tuned representations;
4. constructs a verified four-way tactic-transition dataset; and
5. uses a (state + tactic)-outcome classifier to reorder and prune candidates in a
   controlled ReProver search.

The final report is available at [`writeup/final_project.pdf`](writeup/final_project.pdf).

## Artifact map

- `src/infoview_data/`: Python implementation of dataset construction,
  evaluation, probing, transition labeling, and guided search.
- `lean/`: Lean extraction utilities and a pinned Lean/Mathlib environment.
- `manifests/`: fixed Mathlib file selections used for data construction.
- [`DATASETS.md`](DATASETS.md): schemas, counts, checksums, and release assets
  for the three published datasets.
- `hpc/`: launch scripts for the full experiments.
- `tests/`: unit and integration tests.
- `reports/`: compact reports and plots produced during the experiments.
- `results/`: final readable reports, machine-readable summaries, and
  theorem-level search traces used in the write-up.
- `writeup/`: LaTeX source, figures, bibliography, and compiled final report.

Large generated datasets, model checkpoints, activation arrays, and build
caches are intentionally excluded from Git. The repository contains the code,
fixed inputs, experiment definitions, and compact results needed to inspect and
reproduce the project. Full runs require substantial storage and access to GPU
compute.

## Local setup

Create and activate a virtual environment, then install the project in editable
mode with its development dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Verify the installation:

```bash
infoview-data --help
```

## Lean fixtures

The `lean/` directory is a separate Lake project pinned to Lean and Mathlib
`v4.33.1`. Its initial fixture contains small tactic-style proofs in elementary
logic and set reasoning. The project also pins the `lean-extract` source
revision used to collect tactic proof states; Lake compiles it against this
project's Lean toolchain.

To fetch the pinned dependencies and verify the fixtures:

```bash
cd lean
lake update
lake exe cache get
lake build
cd ..
python -m pytest
```

After the Python package and Lean project are set up, extract the fixtures' raw
proof-state traces with:

```bash
infoview-data extract-fixtures
```

The extractor writes unchanged JSONL output under `data/raw/fixtures/`. This
directory is intentionally ignored by Git because it is generated data.

Create one genuine EOF-prefix example after every Lean token with:

```bash
infoview-data build-fixture-prefixes
```

Lean's own parser determines the token boundaries. Each prefix is then opened
by the Lean language server, so the record contains the actual focused goals
and normalized EOF diagnostics. No future proof suffix is included in the
model input. Generated records are written to
`data/intermediate/fixtures/base_prefixes.jsonl`.

Prefix states are collected incrementally by default: one persistent Lean
server receives append-only edits and reuses prior elaboration. The slower
independent-document implementation remains available as a correctness
reference with `--engine reference`.

Canonical records separate `lean_output` (decoded Lean server responses) from
`annotations` (explicitly marked derived metadata used only for analysis and
sampling). Export the model-facing view with:

```bash
infoview-data build-fixture-training
```

The exporter uses a strict whitelist: every training record contains exactly
an `input` string and a `target` string rendered solely from `lean_output`.
Derived annotations are never serialized to the training file.

## Mathlib context pilot

Extract the exact source context active at each declaration in representative
logic and set-theory modules with:

```bash
infoview-data extract-context-pilot
```

The collector asks Lean to parse and elaborate the original Mathlib files. It
tracks imports, namespaces and sections, variables, universes, `open` commands,
local notation, local instances and attributes, syntax/macros, and persistent
options. A command is removed from the active context when its section ends.
Unknown command kinds cause the run to fail instead of being silently omitted.

The output is stored in `data/intermediate/context_pilot/`:

- `contexts.jsonl` contains deduplicated source contexts and a deterministic
  rendering that can later be prepended to a declaration prefix.
- `declarations.jsonl` contains each declaration's exact source span and the
  `context_id` referring to its context.

This context command uses no LLM. It is a deterministic extraction from Lean's
parsed source; the end-to-end command below combines these contexts with
Infoview-prefix examples.

## End-to-end Mathlib pilot

Build contextual Infoview examples for ten representative theorems from
`Mathlib.Logic.Basic` and `Mathlib.Data.Set.Basic` with:

```bash
infoview-data build-mathlib-pilot
```

For label collection, Lean receives the genuine original Mathlib file from its
beginning through the selected cursor. Earlier declarations are therefore
really available during elaboration, while no future proof text is present. The
model-facing input is deliberately smaller: the declaration's active shared
context followed by its current declaration prefix. The target is rendered
only from Lean's goals and diagnostics. In that model-facing rendering, the two
style warnings caused by truncating inside an open scope are shortened to
`<MISSING_END>` and `<EOF_WHITESPACE>`; their exact Lean messages remain intact
in the canonical records.

The command writes:

- `data/intermediate/mathlib_pilot/base_prefixes.jsonl`, the canonical records;
- `data/processed/mathlib_pilot/training.jsonl`, the strict two-field
  (`input`, `target`) model view.

The current pilot produces 158 token-prefix records and ten guaranteed
completion records from ten proofs, for 168 records total. No LLM is used in
selection, extraction, context construction, or serialization.

Create a readable Markdown walkthrough of every cursor position for
`subset_iff_notMem` with:

```bash
infoview-data build-mathlib-pilot-report
```

The report contains the original theorem and, for every prefix, the exact
model-facing input followed by its normalized Infoview training target.

## Mathlib Stage 2

Automatically collect every single, named theorem or lemma with a proof from
`Mathlib.Logic.Basic` and `Mathlib.Data.Set.Basic`:

```bash
infoview-data build-mathlib-stage2
```

Unlike the ten-theorem pilot, this command contains no theorem-name list. Lean
identifies declaration kinds, proof forms, and token boundaries directly in the
original parsed declaration. This supports tactic proofs, direct terms,
equation-style proofs, and `where` bodies without reparsing a proof fragment in
isolation. In the two pilot modules the catalog selects 453 declarations and
3,643 proof-token prefixes. Extraction adds one post-declaration completion
sample per proof, for 4,096 total records, and requires every completion sample
to contain no focused goals and no Lean errors.

Outputs are written to:

- `data/intermediate/mathlib_stage2/base_prefixes.jsonl` for complete canonical
  records;
- `data/processed/mathlib_stage2/training.jsonl` for strict `input`/`target`
  records;
- `data/intermediate/mathlib_stage2/summary.json` for coverage and distribution
  statistics.

Cross-check representative goal states with the slower independent-document
engine using:

```bash
infoview-data verify-mathlib-stage2-reference
```

The check covers ordinary theorems, direct `lemma` syntax, both source modules,
incomplete syntax, completed proofs, and the nested-tactic endpoint whose cursor
still displays a local goal. Goals must match exactly. Diagnostics are reported
separately after ignoring the two truncation-linter warnings: the reference
engine's required query comments suppress those warnings and can alter an EOF
parser message for an unfinished tactic.

## Full-corpus inventory

Before collecting the full dataset, inventory every Lean file under
`Mathlib/Logic/` and `Mathlib/Data/Set/` with:

```bash
infoview-data build-corpus-inventory
```

This is a read-only size estimate: Lean parses the source and counts proofs and
proof-token boundaries, but it does not request Infoview states. It applies the
same automatic selection rule as Stage 2. The current pinned Mathlib version
contains 112 candidate files, 4,590 eligible declarations, and 57,734 expected
token-prefix records in this directory-based scope. Adding one guaranteed
completion record per declaration gives 62,324 expected records in total.

The command writes a detailed machine-readable inventory to
`data/intermediate/corpus_inventory/inventory.json` and an all-files review
table to `reports/corpus_inventory.md`.

The frozen final scope is the exact 281-file list in
`manifests/elementary_discrete_math.json`. Inventory that precise list with:

```bash
infoview-data inventory-mathlib-manifest \
  --manifest manifests/elementary_discrete_math.json
```

For the pinned Mathlib version, this selects 9,511 completed proofs and predicts
141,945 token-prefix records plus 9,511 guaranteed completed-proof records, or
151,456 records in total. The detailed outputs are
`data/intermediate/manifest_inventory/inventory.json` and
`reports/manifest_inventory.md`.

## Resumable corpus extraction

Extract an exact file manifest into independent, restartable shards with:

```bash
infoview-data build-mathlib-shards \
  --manifest manifests/elementary_discrete_math.json
```

Manifest file paths are relative to the project root. Each listed Lean file is
processed independently under `data/shards/mathlib_positive/<module>/`, with
canonical records, strict model-facing training records, source contexts,
declaration metadata, a summary, and `status.json`.

A shard is skipped only when its source, pinned Lean environment, pipeline
version, and every artifact checksum still match its completed status. Failed
or interrupted files are rebuilt on the next invocation without repeating
verified files. Pass `--force` to rebuild every manifest entry. The process
returns a nonzero exit status if any file fails and writes an aggregate
`run_summary.json`.

## Parallel extraction on NYU Torch

After transferring the project to `$SCRATCH/lean-infoview-data` and completing
`hpc/setup_torch.sbatch`, submit the full positive extraction with:

```bash
bash hpc/submit_torch_array.sh
```

The submission command deterministically balances all 281 files across 16
array tasks, allows at most eight tasks to run concurrently, and writes every
module into the shared resumable `data/shards/mathlib_positive/` tree. The
parts are checked for exact, nonoverlapping coverage of all 151,456 expected
records before submission. Each task has its own log and run summary, so the
tasks never overwrite one another.

A dependent validation job runs after the complete array. It checks all 281
source and artifact checksums and requires the extracted declaration, token,
completion, and total-record counts to equal the frozen inventory. Re-running
the same submission command is safe: valid modules are skipped and only
missing, failed, or checksum-invalid modules are rebuilt.

## Positive-dataset quality audit

After downloading and unpacking a complete extraction, audit every canonical
record against its strict model-facing projection with:

```bash
infoview-data audit-positive-dataset \
  --manifest manifests/elementary_discrete_math.json
```

The audit revalidates every canonical shard, reconstructs every training pair,
checks theorem grouping and contradictory duplicate inputs, and reports topic,
state, diagnostic, repetition, and character-length distributions. It writes a
machine-readable summary to
`data/intermediate/positive_dataset_audit/summary.json`, a concise report to
`reports/positive_dataset_audit.md`, and exact deterministic examples to
`reports/positive_dataset_audit_samples.md`.

## Theorem-level train/validation/test split

Freeze a reproducible 80%/10%/10% split of the original proof declarations
with:

```bash
infoview-data split-positive-dataset \
  --manifest manifests/elementary_discrete_math.json
```

The command hash-shuffles parent declaration IDs using a fixed seed and assigns
exact proof counts to the three splits. Every prefix and completion from one
proof remains together. Future corrupted or otherwise synthesized variants must
look up their `parent_id` in the same assignment file, preventing leakage across
splits. The source of truth is
`data/intermediate/positive_dataset_split/assignments.jsonl`; aggregate counts
are in `summary.json`, with a readable report at
`reports/positive_dataset_split.md`. This step does not duplicate or filter the
model-facing records.

## ReProver compatibility pilot

Test whether the 300M-parameter LeanDojo ReProver tactic generator produces
useful attempts under this project's current Lean and Mathlib environment. This
is deliberately an analysis-only experiment: none of its artifacts are added
to the SFT dataset automatically.

The pilot is split into three restartable stages:

```bash
infoview-data prepare-reprover-pilot \
  --manifest manifests/elementary_discrete_math.json

infoview-data generate-reprover-pilot

infoview-data evaluate-reprover-pilot
```

Preparation deterministically selects 100 different theorems from the training
split, balances mathematical areas and start/middle/late proof positions, and
requires each checkpoint to be a parsed prefix with open Lean goals rather than
an unfinished syntax fragment. ReProver receives only Lean's textual proof
state and generates five ranked tactics by deterministic beam search. Every
tactic is then appended to the genuine original Mathlib file prefix and checked
with the pinned Lean v4.33.1 environment.

The evaluator preserves Lean's exact goals and diagnostics and adds separate,
derived analysis labels: closed goal, accepted with goals remaining,
recognized-tactic failure, unknown name or tactic, invalid syntax, or system
error. These labels are never model-facing data. Outputs are:

- `data/intermediate/reprover_compatibility_pilot/checkpoints.jsonl`;
- `data/intermediate/reprover_compatibility_pilot/proposals.jsonl`;
- `data/intermediate/reprover_compatibility_pilot/results.jsonl`;
- `data/intermediate/reprover_compatibility_pilot/summary.json`;
- `reports/reprover_compatibility_pilot.md`.

The generation stage needs the optional dependencies installed with
`pip install -e '.[reprover]'`. On NYU Torch, after syncing the project, all
three stages can be submitted together on one small GPU with:

```bash
sbatch hpc/reprover_pilot.sbatch
```

## Full ReProver attempt collection

The completed 1,000-state scale check is reused rather than regenerated.  The
full checkpoint inventory preserves those records and uses a fixed random seed
to select at most three clean open-goal locations per eligible proof across the
train, validation, and test splits. Same-line and unusual insertion locations
remain eligible. Inputs are also checked against ReProver's byte-level token
limit before selection. In the pinned corpus this gives 8,588 checkpoints:
1,000 already complete and 7,588 new checkpoints.

The full run is restartable and keeps every generated example in the split of
its parent proof.  Generation runs once on one GPU.  Lean evaluation is grouped
by original Mathlib source file, balanced across 16 CPU array tasks, and merged
only after exact proposal coverage and the absence of system errors are
verified.  The final merge combines the saved scale-check results with the new
results, producing 42,940 checked attempts without rechecking the first 5,000.

After the local checkpoint files and updated project code have been synced to
Torch, submit the complete dependency chain with:

```bash
bash hpc/submit_reprover_full.sh
```

The four stages are GPU generation, CPU partitioning and one-time Lean build,
parallel CPU evaluation, and final merge/validation.  The combined artifacts
are written under `data/intermediate/reprover_full`, with a readable report at
`reports/reprover_full.md`.

Audit those checked attempts for the proposed four-way tactic-outcome probe
with:

```bash
infoview-data audit-reprover-transitions
```

This joins every candidate to its saved before/after goal states and derives
the preliminary labels `error`, `unchanged`, `changed_open`, and `closed`. It
writes compact analysis records under
`data/intermediate/tactic_outcome_audit/` and readable reports under
`reports/`. This step does not rerun Lean or create model-facing training
examples. Because the saved before/after states used two pretty-printing paths,
unchanged examples remain provisional until they are rechecked through one
consistent Lean path.

### Clean four-way transition pilot

The transition pilot restricts the experiment to checkpoints immediately after
`by`. At those locations, every ReProver completion is unambiguously a new
tactic; completions at arbitrary inline locations can instead become an
argument to the preceding tactic and are therefore excluded from this first
experiment.

Prepare the frozen local inventory with:

```bash
infoview-data prepare-reprover-transition-pilot
```

The pinned data yields 4,005 checkpoints and retains their 20,025 existing beam
proposals. To obtain more naturally occurring unchanged transitions, the HPC
run also samples 10 additional candidates at each training checkpoint and 40
at each validation/test checkpoint. Exact tactic duplicates are removed; the
remaining natural label distribution is not rebalanced.

After syncing the updated code and
`data/intermediate/reprover_transition_pilot/` to Torch, submit the entire
dependency chain with:

```bash
bash hpc/submit_reprover_transition_pilot.sh
```

The chain performs sampled GPU generation, combines and partitions proposals,
evaluates each prefix and prefix-plus-tactic incrementally in the same Lean
document, and merges the exact four-way labels `error`, `unchanged`,
`changed_open`, and `closed`. Results are written under
`data/intermediate/reprover_transition_pilot/`, with a readable report at
`reports/reprover_transition_pilot.md`.

That post-`by` run is only a systems pilot: its many candidates share the same
initial proof locations, so it is not used as the scientific transition
dataset. A later bounded-search smoke test also remains a systems experiment:
its intermediate states are created by ReProver's own search and therefore
depend on ReProver succeeding in earlier rounds.

After syncing the project to Torch, submit the restartable eight-round search
with:

```bash
bash hpc/submit_reprover_search_smoke.sh
```

GPU jobs generate five ReProver candidates for one frontier state per active
theorem; dependent CPU jobs ask Lean to label them as `error`, `unchanged`,
`changed_open`, or `closed` and add only accepted changed states to the search
frontier. Final examples and the full audit trail are written under
`data/intermediate/reprover_search_smoke/`; the readable summary is
`reports/reprover_search_smoke.md`.

### Original-proof transition smoke test

The scientific replacement freezes locations from original completed Mathlib
proofs, not from ReProver search trajectories. It first identifies proofs that
actually begin with `by`. Within each proof it finds conservative Lean-valid
boundaries: the initial position after `by`, or a later open-goal prefix that
ends before the next original proof line and has no substantive error other
than unfinished goals. It chooses one location per proof with a fixed seed,
before observing any ReProver output.

The 200-location smoke sample preserves the existing proof-level 80/10/10
train/validation/test split. ReProver produces five candidate next tactics per
location. Exact duplicate tactics are removed, and Lean then records the
before-state and attempted after-state through the same extraction path. Every
selected proof remains represented even if all five suggestions fail.

After syncing the code to Torch, submit the dependency chain with:

```bash
bash hpc/submit_reprover_original_transition_smoke.sh
```

The three jobs prepare and freeze the 200 locations, generate 1,000 raw
ReProver candidates on one GPU, and deduplicate plus verify the retained
transitions on CPU. Artifacts are written under
`data/intermediate/reprover_original_transition_smoke/`; readable preparation
and result reports are written under `reports/`.

After the smoke sample passes its structural and manual audit, scale the same
unchanged method to every eligible proof with:

```bash
bash hpc/submit_reprover_original_transition_full.sh
```

The pinned inventory contains 4,123 proof-disjoint locations and therefore
20,615 raw five-candidate proposals. The launcher freezes all locations,
generates tactics once, partitions whole Mathlib source files across 16 CPU
tasks, verifies every transition, and merges only exact complete coverage.
Full artifacts are written under
`data/intermediate/reprover_original_transition_full/`.

## Final model-facing dataset

Combine the positive snapshots and checked ReProver attempts with:

```bash
infoview-data build-final-dataset \
  --manifest manifests/elementary_discrete_math.json
```

This writes `train.jsonl`, `validation.jsonl`, and `test.jsonl` under
`data/processed/final/`. Every line has exactly two strings, `input` and
`target`; identifiers, provenance, split information, and derived ReProver
outcome labels are kept in separate files under
`data/intermediate/final_dataset/` and cannot reach the model accidentally.

The build keeps all positive snapshots except the 29 previously reviewed
targets of at least 10,000 characters. It also omits 2,193 ReProver attempts
whose exact input is already present among the positive snapshots, since those
attempts add no new input and the two extraction routes can render harmless
end-of-file details differently. The current result has 192,174 distinct
inputs: 151,427 positive examples and 40,747 ReProver additions.

Before approving the files, the command verifies the original source and
attempt hashes, exact source counts, the model-field whitelist, unique inputs,
and the absence of proof-parent or exact-input overlap across splits. A full
machine-readable audit is written to
`data/intermediate/final_dataset/summary.json`; representative readable
examples are in `reports/final_dataset.md`.

## Qwen tokenization and pretrained baseline

Audit the final model-facing files with the exact Qwen2.5-Coder-3B tokenizer:

```bash
infoview-data audit-tokenization --model Qwen/Qwen2.5-Coder-3B
```

The current audit covers all 192,174 examples. The combined prompt and target
length has a median of 336 tokens, a 99th percentile of 1,122, and a maximum of
4,429. The detailed result is in
`reports/qwen2_5_coder_3b_tokenization.md`.

The pretrained comparison uses a frozen set of 200 validation examples. It can
be prepared locally and evaluated on Torch with:

```bash
infoview-data prepare-qwen-baseline
sbatch hpc/qwen_baseline.sbatch
```

Its sample and predictions remain under
`data/intermediate/qwen_pretrained_baseline/`, separate from the training
files.

## Full-weight SFT smoke test

Prepare the small training run with:

```bash
infoview-data prepare-qwen-sft-smoke
```

This deterministically selects 4,096 examples from the training split without
balancing mathematical subjects. It keeps the natural source mixture, excludes
examples above the smoke run's 2,048-token limit, and stores provenance in a
separate index. The model-facing training file still contains only `input` and
`target`.

After syncing the code and `data/intermediate/qwen_sft_smoke/` to Torch, launch
the experiment with:

```bash
sbatch hpc/qwen_sft_smoke.sbatch
```

The job updates all Qwen2.5-Coder-3B parameters for 100 optimizer steps using
two L40S GPUs, saves a standard final model under
`artifacts/qwen_sft_smoke/final`, and evaluates that model on the same frozen
200 validation examples used by the pretrained baseline. This is a pipeline
and learning-signal check, not the final training run.

Before the full four-GPU run, freeze the 20 longest training examples and run
the worst-case sequence-memory check with:

```bash
infoview-data prepare-qwen-sft-4gpu-stress
sbatch hpc/qwen_sft_4gpu_stress.sbatch
```

These examples span 3,178--4,429 Qwen tokens, so a successful run verifies
four-GPU full-weight updates and saving at the maximum length present in the
final training split.

If the account is limited to two GPUs, run the same longest-example check with
`hpc/qwen_sft_2gpu_stress.sbatch`. It preserves the effective batch size by
using eight accumulation steps instead of four.

## Full Qwen SFT run

The production run uses all 156,113 training examples in their natural source
mixture, permits sequences up to 8,192 tokens, and trains all model parameters
for three epochs on two L40S GPUs:

```bash
sbatch hpc/qwen_sft_full.sbatch
```

Every 1,000 optimizer steps, the job evaluates loss on the frozen 200-example
validation sample and writes a restartable checkpoint. It retains the best
validation checkpoint and the most recent checkpoints. If the 47.5-hour job is
interrupted or reaches its wall-time limit, submitting the same script again
automatically resumes from the newest complete checkpoint. The held-out test
split is not read by this job.

The completed run selected checkpoint 9,000 by validation loss and obtained
46.5% exact match, 91.5% correct goals/no-goals state, and 88.7% mean character
similarity on the frozen 200-example validation sample. A detailed audit of all
107 non-exact predictions can be reproduced with:

```bash
infoview-data audit-qwen-predictions \
  --sample data/intermediate/qwen_pretrained_baseline/sample.jsonl \
  --predictions data/archives/qwen_sft_full_2026-11-24/evaluation/predictions.jsonl \
  --summary data/intermediate/qwen_sft_full/error_audit.json \
  --cases data/intermediate/qwen_sft_full/nonexact_cases.jsonl \
  --report reports/qwen_sft_full_error_audit.md \
  --all-cases-report reports/qwen_sft_full_nonexact_cases.md
```

## One-time held-out test evaluation

Only after training and validation analysis are complete, prepare every test
example for the final evaluation:

```bash
infoview-data prepare-qwen-heldout-test
```

This preserves all 18,512 test examples and balances them across two generation
parts without changing their contents. After syncing the prepared files and
code to Torch, run both one-GPU parts concurrently and merge them automatically:

```bash
bash hpc/submit_qwen_sft_heldout_test.sh
```

Generation is deterministic and restartable after each batch. The dependent
CPU job refuses to score partial, duplicate, reordered, or non-test data. Its
final predictions and summary are stored under
`data/intermediate/qwen_sft_heldout_test/`, with the readable final report at
`reports/qwen_sft_heldout_test.md`.

## Active-goal linear probes

The probing experiment asks at which internal layers a linear classifier can
predict whether active Lean goals remain, and how this differs between the
base and SFT models. The language models remain frozen. Classifier settings are
selected with proof-level validation folds, then evaluated on proof-disjoint
test data.

The completed pilot uses 2,000 validation and 2,000 exactly
length-and-source-matched test examples. Before launching the full experiment,
the submission script retrains the pilot with 20 decorrelated random-label
controls and requires their mean scores to remain close to chance.

Run the full experiment on Torch with:

```bash
bash hpc/submit_active_goal_probe_full.sh
```

The workflow extracts all 37 final-token representations for every validation
and test example from both frozen models. It then trains the 74 layer/model
classifiers as parallel CPU jobs. Results are reported on both the natural
18,512-example test set and the 14,022-example test subset exactly matched for
prompt-token length and source type. The final comparison is written to
`reports/active_goal_probe_full_results.md`.

After the classifiers finish, add proof-level uncertainty intervals and the
layer curve with:

```bash
sbatch hpc/active_goal_probe_full_analysis.sbatch
```

This resamples whole proof parents 2,000 times, writes a machine-readable CSV,
and creates `reports/active_goal_probe_layer_curve.svg`. Resampling whole proofs
avoids pretending that their many related snapshots are independent.

## Zero/one/multiple-goal linear probes

The next probe asks a more detailed question: can a linear classifier tell
whether Lean has zero, exactly one, or multiple active goals? It reuses the
already extracted base- and SFT-model activations, so it requires no new GPU
work.

Prepare the labels and the exact length/source-matched control test locally:

```bash
infoview-data prepare-goal-count-probe
```

The current data contains 17,549 validation examples and 18,512 natural test
examples. The matched test has 2,742 examples: exactly 914 from each class.
Labels come directly from Lean's normalized Infoview targets.

After syncing the code and prepared manifests to Torch, run:

```bash
bash hpc/submit_goal_count_probe.sh
```

This trains one class-balanced linear classifier for every layer of each frozen
model, using the same proof-level validation folds as the binary probe. It
reports balanced accuracy on the natural test and on the controlled test, and
trains 20 random-label controls per classifier. The final readable comparison
is written to `reports/goal_count_probe_full_results.md`.

After training finishes, create proof-level uncertainty intervals and the
layer curve with:

```bash
sbatch hpc/goal_count_probe_analysis.sbatch
```

The graph is written to `reports/goal_count_probe_layer_curve.svg`.

## Four-way transition-outcome linear probes

This experiment asks whether the frozen base and SFT models internally encode
the verified outcome of a proposed next tactic. Each model receives only the
attempted Lean code. A separate linear classifier at every representation
predicts one of four Lean-derived labels: `error`, `unchanged`,
`changed_open`, or `closed`.

The natural proof-disjoint transition split is preserved: 16,690 train,
1,985 validation, and 1,940 test transitions. Class-weighted classifiers retain
every example. The unchanged class is very small (89/15/6 across the three
splits), so its six-example test recall is reported explicitly as an unstable
limitation rather than repaired by synthetic resampling.

After syncing the implementation, manifests, and full transition results to
Torch, submit the complete dependency chain with:

```bash
bash hpc/submit_transition_outcome_probe.sh
```

The workflow prepares and verifies the manifests, extracts all 37 final-token
representations from the frozen base and SFT models, trains 74 class-weighted
linear probes with validation-only setting selection and random-label controls,
then writes the final comparison to
`reports/transition_outcome_probe_results.md`.

## Classifier-guided ReProver search

This is the first practical use of the four-way transition classifier. Two
searches start from the same theorem, receive the same five cached ReProver
candidates at every shared proof state, and receive the same logical Lean-call
budget. The ordinary search uses ReProver's rank. The guided search moves
candidates predicted as `closed` or `changed_open` ahead of candidates predicted
as `unchanged` or `error`; it never discards or replaces a candidate.

The classifier representation is selected using validation accuracy only. The
held-out test results do not choose the layer. Search follows accepted changed
states depth-first and backtracks when a branch is exhausted. Reports include
the theorem success curve at several Lean-call limits, paired theorem outcomes,
and calls used on jointly solved theorems.

Run the 40-theorem validation smoke test first:

```bash
bash hpc/submit_guided_search_smoke.sh
```

After that run validates the full pipeline, the frozen 388-theorem held-out
comparison is available as below. It reports success at 5, 10, 25, and 50
logical Lean calls per theorem:

```bash
bash hpc/submit_guided_search_full.sh
```

The resulting readable reports are
`reports/guided_reprover_search_smoke.md` and
`reports/guided_reprover_search_full.md`.

### Unanimous-bad pruning experiment

This follow-up adds a third search policy. It uses the same classifier ordering,
but if all five candidates at a proof state are predicted as `error` or
`unchanged`, it treats that node as a dead end without charging any logical
Lean calls and backtracks. The ordinary and reorder-only policies remain in the
same run as controls.

Every pruned candidate is still checked by Lean as an audit-only physical
evaluation. Those checks never influence the simulated pruning policy and are
not charged to its logical call count. The report therefore measures both the
calls saved and how often unanimous-bad pruning accidentally hid a genuinely
state-changing or proof-closing tactic.

Run the 40-theorem validation smoke test first:

```bash
bash hpc/submit_guided_search_pruning_smoke.sh
```

After validating its report, run the frozen 388-theorem held-out experiment:

```bash
bash hpc/submit_guided_search_pruning_full.sh
```

The reports are written to
`reports/guided_reprover_search_pruning_smoke.md` and
`reports/guided_reprover_search_pruning_full.md`.
