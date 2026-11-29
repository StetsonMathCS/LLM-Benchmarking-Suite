# Extended study: what changed relative to the GitHub version

Compared against: `StetsonMathCS/LLM-Benchmarking-Suite`, branch `main`, commit `1e0c2a0`
("Single radar for all models", 2026-10-24).

## 1. Summary

**The framework code did not change.** Every run of the extended study was made with the code
at commit `1e0c2a0`. What the extended study added is new run settings, new stored results,
control submissions, and analysis scripts. Two dataset notes were corrected.

Evidence that the code is the same:

- All 40 run manifests (36 model runs and 4 controls) record `git.sha = 1e0c2a06878b1b971ed67072b6163ec1e296c98c`.
- The copy of the server's working tree taken on 2026-11-11, the day the first rerun started, is
  byte-identical to GitHub `main` for all 152 files outside `reports/`.
- Every manifest records `evaluator_version: revised-v1`, `schema_version: 2.0` and the same
  scoring-profile hash.

One caveat: every manifest also records `git.dirty = true`. The working tree held uncommitted
files during the runs. The config written by `rerun_token_budget.sh` and the new report folders
account for that, but the manifests do not list which files were uncommitted, so please confirm
on the server with `git status` that no tracked source file was modified.

## 2. What was run

| Run | Folder here | Output limit | Context window | Provider timeout | Dates | Models |
|---|---|---|---|---|---|---|
| Main run 1 | `extended_study/results/tok16384` | 16,384 | 20,480 | 1,800 s | 2026-11-11 to 11-12 | 9 |
| Main run 2 | `extended_study/results/tok16384_run2` | 16,384 | 20,480 | 1,800 s | 2026-11-14 to 11-15 | 9 |
| Main run 3 | `extended_study/results/tok16384_run3` | 16,384 | 20,480 | 1,800 s | 2026-11-15 | 9 |
| Lower limit | `extended_study/results/tok4096` | 4,096 | 20,480 | 1,800 s | 2026-11-12 to 11-14 | 9 |
| Controls | `extended_study/controls` | no model | - | - | 2026-11-11 | 4 controls |

Settings that differ from `experiments/final-study.yaml` on GitHub:

- `max_tokens`: 4096 -> 16384 for the main runs (unchanged for the lower-limit run).
- `provider_extras.num_ctx`: not set -> 20480.
- `timeouts.provider_s`: 900 -> 1800.
- `output_dir`: `reports/runs` -> `reports/runs_tok16384`, `reports/runs_tok16384_pass2`,
  `reports/runs_tok16384_pass3`, `reports/runs_tok4096` (the folder names on the server).

Everything else is as in `final-study.yaml`: one sample per record, model-default temperature,
three attempts per request, 60 s evaluator limit, container backend with the
`facets-evaluator:revised-v1` image, generation and evaluation concurrency of 1.

Models in every run: gemma4, nemotron-3.5-lightning, qwen3.8, gpt-oss, qwen3.6, llama3,
ministral-3, phi4-mini, mistral. `final-study.yaml` on GitHub also lists `north-mini-code`,
which is not part of the extended study, and `reports/study` on GitHub holds `deepseek-r1`
rather than `gemma4`.

Some manifests have `status: incomplete`. That is expected: `qwen3.6` returned no response on
the same four records in every 16,384-token run, and three generated test suites were stopped
by the sandbox (one `ministral-3` record in run 1, one `mistral` record in run 3, one
`phi4-mini` record in the 4,096 run).

## 3. Files in this delta

Everything under `repo/` is laid out as it should appear in the repository.

### New folder `extended_study/` (259 files, about 189 MB; the largest file is 8.4 MB)

| Path | What it is |
|---|---|
| `extended_study/CHANGES.md` | This file. |
| `extended_study/README.md` | Contents, the commands that reproduce every number, and the known limits of the stored results. |
| `extended_study/results/` | Four runs x nine models. Each model folder has `results.jsonl` (prompt, raw response, extracted candidate, every dimension score), `manifest.json` and `summary.json`. |
| `extended_study/controls/` | Four control submissions scored by the unmodified evaluator: unchanged input, hard-coded output, generic review, reference answers. |
| `extended_study/analysis/` | Outputs of the analysis scripts (CSV, Markdown and LaTeX tables): `main`, `token_limit`, `repeats`, `rescore`, `rescore_run2`, `rescore_run3`, `dimension_audit`. |
| `extended_study/eslint_env/` | ESLint configuration and package files used for the translation re-scoring (ESLint 9.39.5, eslint-plugin-security 4.2.1). |
| `extended_study/scripts/` | The thirteen scripts below. |

Scripts:

| Script | Purpose |
|---|---|
| `rerun_token_budget.sh` | Launches the reruns through the `facets` CLI (steps `check`, `pull`, `smoke`, `run`, `status`). Writes `experiments/rerun-tok<limit>.yaml` from `final-study.yaml`. |
| `run_controls.py` | Scores the four control submissions through the normal pipeline. No model is called. |
| `facets_analysis.py` | Final scores, bootstrap intervals (10,000 resamples, seed 20261111), alternative profiles, weight perturbation, dimension means. Shared helpers for the other scripts. |
| `facets_paired_diffs.py` | Paired differences between adjacent models with intervals. |
| `facets_controls_table.py` | Controls against the model runs. |
| `facets_compare_runs.py` | 4,096 against 16,384 output tokens. |
| `facets_strict.py` | Output re-check behind the translation finding. |
| `facets_repeats.py` | Variation across the three runs. |
| `facets_rescore.py` | Re-scores stored translations with a configured analyzer and value comparison. Needs Node.js. |
| `facets_dimension_audit.py` | What the auxiliary dimensions responded to (style rules, static checks, runtime, test effectiveness, syntax errors, process-exit scan). |
| `facets_bugfix_static_rescore.py` | Bug-fixing lint and vulnerability checks recomputed with the original program's counts. |
| `paper_figures_tikz.py`, `paper_figures_audit.py` | TikZ/pgfplots sources for the figures. |

The stored results are the copies prepared for the review artifact: user names, host names,
absolute paths and the repository address were replaced with placeholders such as `<repo>`.
No score or response was changed. A scan of this delta found no API keys, tokens or private
keys, and no personal names or addresses (the only e-mail-like strings are placeholders such
as `a@x.com` inside model-generated code).

### Modified files (see `docs_changes.patch`)

| File | Change |
|---|---|
| `datasets/datasets.md` | "LLM Testing Suite" -> "FACETS". **The code-review records are no longer attributed to Microsoft CodeReviewer**; they are described as seeded-defect functions with reference reviews, as in the paper. Also states that the evaluated version does not use `expected_reviews`. |
| `datasets/TEST_GENERATION.md` | A local Windows path in an example command replaced with `<repo>`. |

**Please check the code-review attribution before merging.** GitHub currently says the records
were adapted from CodeReviewer; the paper says they are seeded-defect functions written for this
study. Only one can be right. The records look hand-built (short functions with reviews tagged
`[SECURITY]`, `[BUGS]`, and so on), but whoever made them should confirm, and the paper and this
file should then say the same thing. `datasets.md` carries an HTML comment marking this.

### Not included

- `scripts/` at the repository root is ignored by `.gitignore` (`/scripts`), which is why the
  analysis scripts were never on GitHub. They are placed in `extended_study/scripts/` so that
  the ignore rule does not need to change.
- The datasets, prompts and scoring profile are already on GitHub and are unchanged.
- The raw server folders (`reports/runs_tok16384` and so on) are not included; the anonymized
  copies above carry the same scores and responses.
- The paper source and the figures folder.

## 4. How to apply

```bash
git clone https://github.com/StetsonMathCS/LLM-Benchmarking-Suite && cd LLM-Benchmarking-Suite
git rev-parse --short HEAD            # expect 1e0c2a0; if main has moved, review the two dataset notes by hand
git checkout -b extended-study
bash /path/to/ASPECTS_github_delta/apply_delta.sh .     # copies repo/ into the checkout; does not run git add or commit
git status --short | head
git add extended_study datasets/datasets.md datasets/TEST_GENERATION.md
git commit -m "Add extended study: 16,384-token runs, controls, analysis scripts and outputs"
git push -u origin extended-study     # then open a pull request
```

Add files by name as above. Avoid `git add -A`: the working tree on the server holds other
untracked files.

To check the copy, run one analysis from inside `extended_study/` and compare with the stored
output (needs Python 3.10+ and `numpy`):

```bash
cd extended_study
python3 scripts/facets_bugfix_static_rescore.py --runs results/tok16384 results/tok16384_run2 results/tok16384_run3 --controls controls --out /tmp/check
diff /tmp/check/25a_bugfix_static_by_model.csv analysis/dimension_audit/25a_bugfix_static_by_model.csv && echo identical
```

## 5. Timing and naming

- **Double-anonymous review.** The submission is anonymous and the repository is public under
  the authors' organization. Consider pushing to a private branch or waiting for the decision,
  and keep the paper's new title out of the public README until then.
- **Name.** The paper now calls the framework ASPECTS. The repository, package and command are
  still `facets`, and the stored manifests say `facets-evaluator:revised-v1`. Nothing in this
  delta renames anything. If the repository is renamed later, the stored manifests should stay
  as they are, because they record what was run.

## 6. Evaluator defects found by the audit and not fixed in the code

The paper reports these and re-scores stored responses where that was possible. The code on
GitHub still behaves as described, so they are candidates for a follow-up change.

| Area | Behavior in `1e0c2a0` | Where the evidence is |
|---|---|---|
| Translation lint and vulnerability checks | ESLint 6.4.0 runs without a configuration and exits; the unreadable report is counted as zero findings, so both checks give full credit. | `extended_study/analysis/dimension_audit/24f_static_checks.csv`, `analysis/rescore/` |
| Bug-fixing lint and vulnerability checks | Stored results carry the note "No original code provided for comparison"; every non-empty repair scores 1.0. | `24f_static_checks.csv`, `25_bugfix_static_rescore.md` |
| Python lint count | `_lint_python` counts colons in the pylint report, four or five per message. | `benchmarks/dimensions/linting.py` |
| Translation output check | Text comparison rejects equivalent values printed differently (for example `12.0` and `12`); the dataset's own JavaScript references fail on 11 of 30 records. | `24e_translation_reference.csv`, `analysis/main/19d_output_recheck.csv` |
| Reference test success | The harness prints its marker before calling the trusted checker; a process that exits with status 0 during the check would pass. No stored response does this. | `24k_process_exit_calls.csv` |
| Code consistency | Text rules, no parsing: docstrings trip the quotation rule, `unittest` method names trip the naming rule, lines ending in a brace trip the semicolon rule. | `24a` to `24c` |
| Runtime analysis | Workloads last 1.0 to 8.5 microseconds; the reference timed against itself scores below 1.0 on 12 of 20 records. | `24g_runtime_reference_against_itself.csv` |
| Review similarity | Two reference similarities of 1.0000001 are rejected as out of range. | `controls/control-reference` |
| Refactoring harness | 12 of 20 harnesses accept the unchanged input. | `controls/control-echo` |
| Sandbox terminations | A generated test suite stopped by the sandbox is labelled an infrastructure error instead of a candidate timeout. | run manifests with `status: incomplete` |
| Analyzer preflight | The evaluator checks for a missing analyzer executable but not for a missing analyzer configuration, so the ESLint failure was not caught before the runs. | Section 5.5 of the paper |

## 7. Figure scripts

The paper's Figures 2, 3 and 4 were restyled for the submission. `paper_figures_tikz.py` and
`paper_figures_audit.py` were updated to match, and their output was compared line by line with the
figure code in the paper source: no difference. No data changed.

| File written by the scripts | Figure in the paper | What changed in the drawing |
|---|---|---|
| `fig3_heatmap.tex` | Figure 2, mean task scores by model | Shading runs from 30 to 100 with a tick every 10 points; each number is printed in white or dark ink, whichever contrasts more with its cell. |
| `fig4_repeats.tex` | Figure 3, run-to-run variation | Run 1 is a filled dot and runs 2 and 3 are hollow; thinner mean tick; a dagger on a model whose score is a lower bound in every run. |
| `fig5_controls.tex` | Figure 4, control and model scores by task | Tasks in the order of the tables; models and controls in separate lanes; values beside the markers; controls that scored above at least one model are outlined with a bold value; control markers use the new colour `facetsctrl`. |

`facets_figstyle.tex` (written by `paper_figures_tikz.py`) now also defines `facetsctrl`.
The other figure files the scripts write (`fig2_radar`, `fig4_violin`, `fig5_score_vs_size`,
`fig6_task_means`, `fig6_token_limit`) are not printed in the submitted paper and are unchanged.
