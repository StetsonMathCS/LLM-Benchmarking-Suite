# Extended study: stored results, controls and analysis scripts

This folder holds the stored results behind every number, table and figure in the
paper, and the scripts that compute them. Nothing here needs a GPU or a model: the
analysis reads the stored per-record results.

All runs in this folder were made with the framework code at commit `1e0c2a0` of this
repository (recorded in every `manifest.json`). `CHANGES.md` in this folder lists what was
added for the extended study and what was left unchanged. Run the commands below from
inside `extended_study/`.

Identifying strings (user names, host names, absolute paths, repository address)
were replaced with placeholders such as `<repo>`. No scores or responses were changed.

## Contents

| Folder | What it holds |
|---|---|
| `results/tok16384/<model>/` | First run of the nine models with an output limit of 16,384 tokens (the run reported in the paper's tables unless stated otherwise). `results.jsonl` has one line per record (prompt, raw response, extracted candidate, every dimension score with its status and diagnostics). `manifest.json` records the model identifier, generation settings, dataset and prompt hashes, evaluator version and scoring-profile hash. `summary.json` has the task and final scores. |
| `results/tok16384_run2/`, `results/tok16384_run3/` | Second and third runs of the same configuration, with identical settings. |
| `results/tok4096/<model>/` | The same nine models with the output limit set to 4,096 tokens and everything else unchanged. |
| `controls/` | The four control submissions that involve no model: input returned unchanged (`control-echo`), a program that prints the expected output (`control-fixed_output`), one generic review (`control-generic_review`), and the dataset's reference answers (`control-reference`). |
| `../datasets/` | The task datasets (repository root). |
| `../profiles/revised-v1.yaml` | The scoring profile (repository root). Every manifest also stores the profile it used. |
| `scripts/` | Analysis and figure scripts, and the scripts used to launch the runs and the controls. |
| `analysis/main/` | Outputs of the analysis on the main runs (scores with intervals, paired differences, alternative profiles, weight perturbation, dimension means, control comparison). |
| `analysis/token_limit/` | Comparison of the 4,096 and 16,384 runs. |
| `analysis/rescore/` | Re-scoring of the stored translation responses of the first run under configured JavaScript checks, value-based output comparison, and both. `analysis/rescore_run2/` and `analysis/rescore_run3/` hold the same for the other two runs. |
| `analysis/repeats/` | Variation between the three runs: per-run scores, mean and standard deviation, ranks, record-level agreement. |
| `analysis/dimension_audit/` | What the auxiliary dimensions responded to: the code-consistency checks recomputed from the output text and what triggers them, final scores without code consistency with paired intervals, the dataset's own JavaScript translations under the evaluator's comparison rule, static checks that made no comparison, the runtime measure of the reference timed against itself, the components of generated-test effectiveness, and failures reported as syntax errors. `24_dimension_audit.md` is the summary. |
| `eslint_env/` | The ESLint configuration and package files used for the re-scoring (`npm install` restores the packages). |

## Reproducing the numbers

Requires Python 3.10 or later with `numpy` (and `matplotlib` unless `--no-figures` is given).

```bash
# final scores, bootstrap intervals, alternative profiles, weight perturbation, dimension means
python3 scripts/facets_analysis.py --runs results/tok16384 --out out/main --skip-paper-check

# paired differences between models
python3 scripts/facets_paired_diffs.py --runs results/tok16384 --out out/main

# control submissions against the model runs
python3 scripts/facets_controls_table.py --models results/tok16384 --controls controls --out out/main

# effect of the output token limit
python3 scripts/facets_compare_runs.py --before results/tok4096 --after results/tok16384 --out out/token_limit

# output re-check used for the translation finding
python3 scripts/facets_strict.py --runs results/tok16384 --controls controls --out out/main --no-figures

# variation between the three runs
python3 scripts/facets_repeats.py --runs results/tok16384 results/tok16384_run2 results/tok16384_run3 --low results/tok4096 --out out/repeats

# what the auxiliary dimensions responded to (add --node to also run the dataset's JavaScript versions; needs Node.js)
python3 scripts/facets_dimension_audit.py --runs results/tok16384 results/tok16384_run2 results/tok16384_run3 --low results/tok4096 --controls controls --datasets ../datasets --out out/dimension_audit

# bug-fixing static checks with the original program supplied, computed from the stored finding counts (nothing is executed)
python3 scripts/facets_bugfix_static_rescore.py --runs results/tok16384 results/tok16384_run2 results/tok16384_run3 --controls controls --out out/dimension_audit

# figures (TikZ/pgfplots sources)
python3 scripts/paper_figures_tikz.py --runs results/tok16384 --out out/figures
python3 scripts/paper_figures_audit.py --main out/main --limit out/token_limit --repeats out/repeats --out out/figures
# fig3_heatmap.tex is Figure 2 of the paper, fig4_repeats.tex is Figure 3, fig5_controls.tex is Figure 4

# re-scoring of the stored translation responses (needs Node.js; run `npm install` in eslint_env/ first)
python3 scripts/facets_rescore.py --runs results/tok16384 --controls controls --eslint-env eslint_env --out out/rescore
```

Resampling settings: 10,000 bootstrap resamples and 10,000 weight draws, seed 20261111
(the defaults of the scripts). Records are resampled within each task; the 80 problems
shared by code generation and test generation are drawn once for both tasks.

The re-scoring used ESLint 9.39.5 with its recommended rules and eslint-plugin-security 4.2.1 with its
recommended rules; `analysis/rescore/22_rescore_versions.json` records the versions.

## Re-running the models

`scripts/rerun_token_budget.sh` (steps `check`, `pull`, `smoke`, `run`, `status`) launches
the runs through the framework's command-line interface against a local Ollama server.
`scripts/run_controls.py` scores the control submissions through the unmodified evaluator.
Both are run from the repository root with the study's Python environment.

## Known limits of the stored results

- `qwen3.6` has four records without a response in each 16,384-token run (the model runner
  crashed on the same records every time); they are scored as zero, which makes its score a lower bound.
- The 16,384-token configuration was run three times and the 4,096-token configuration once; generation is not seeded.
- On translation, `eslint` reported no finding on any output (it is run without a
  configuration file, so it exits with an error instead of analyzing the file, and the
  evaluator counts unparseable linter output as zero findings), so the linting and vulnerability dimensions did not discriminate there.
- `analysis/main/19d_output_recheck.csv` lists every output mismatch with the expected
  and generated strings and whether the two parse to the same value (the translation re-check).
- On bug fixing, the task passes no original program to the linting and vulnerability dimensions, so both return 1.0 for
  every non-empty output without making a comparison (`analysis/dimension_audit/24f_static_checks.csv`).
  Applying the evaluator's comparison formulas to the stored finding counts, with each original program's counts taken
  from `control-echo`, lowers three final scores of the first run by 0.05 to 0.42 points and changes no rank there; in the third run it
  reverses the fourth and fifth places, which were 0.05 points apart
  (`analysis/dimension_audit/25_bugfix_static_rescore.md`).
- Code consistency is computed from the output text without parsing it. `analysis/dimension_audit/24a` to `24c` show which
  check fails and what triggers it: docstrings in code generation, `unittest` method names in test generation, and lines
  ending in a brace in translation.
- Runtime analysis times workloads that last a few microseconds; the reference implementation timed against itself scores
  below 1.0 on 12 of 20 records (`analysis/dimension_audit/24g_runtime_reference_against_itself.csv`).
- The reference-test rule accepts a record when the harness marker (printed before the trusted check is called) is in the
  output and the exit status is zero, so a candidate that ended the process with status zero during the check would pass.
  A static scan found no process-exit call, and no reference to the test module or the interpreter's module table, in any
  stored code-generation output (`analysis/dimension_audit/24k_process_exit_calls.csv`).
