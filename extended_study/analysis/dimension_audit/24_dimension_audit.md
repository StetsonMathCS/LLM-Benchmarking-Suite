# Dimension audit

Runs: results/tok16384, results/tok16384_run2, results/tok16384_run3 (the first is the run reported in the tables).

## Code consistency (24a-24c)
The stored code-consistency score was recomputed from the output text for 3539 scored outputs; it differs on 0.
Outputs failing each check (nine models, run 1): code_generation: indentation 0.0%, naming 4.8%, quotes 17.6% (n=1475); bug_fixing: indentation 0.0%, naming 0.0%, quotes 1.4% (n=277); refactoring: indentation 0.0%, naming 0.0%, quotes 10.0% (n=180); translation: indentation 0.0%, naming 0.0%, quotes 0.7%, semicolons 48.1% (n=270); test_generation: indentation 0.0%, naming 83.3%, quotes 17.3% (n=717).
HumanEval reference solutions (reference control, code generation): quotes check fails on 32.3%, naming check on 5.5% of 164.
Unchanged-input control on translation: semicolon check fails on 100.0% of 30.
Translation, semicolon check: of the 130 failing outputs, 123 would pass if lines ending in a brace were not counted; on average 51% of their lines end in a brace.
Code generation, quotes check: fails on 239 of 759 outputs with a triple-quoted docstring (31.5%) and 21 of 716 without one (2.9%); in 38 of the 260 failures the string literals outside docstrings mix both quote styles.
Of the 759 outputs with a docstring, 597 repeat the docstring of the prompt (at least five of its first six words of four or more letters); for 33 the prompt docstring is too short to tell.
Share of outputs with a docstring / failing the quotes check, by model: gemma4 100.0% / 36.0%; nemotron-3.5-lightning 46.0% / 11.7%; qwen3.8 69.5% / 25.0%; gpt-oss 98.2% / 26.2%; qwen3.6 70.1% / 23.8%; llama3 1.8% / 1.2%; ministral-3 6.1% / 3.0%; phi4-mini 18.3% / 12.8%; mistral 53.0% / 18.9%.
Across the nine models, Spearman correlation between mean code consistency and mean reference test success (code generation): -0.63.
Test generation, naming check: fails on 597 of 717 suites (83.3%): 586 of 595 unittest-style suites (98.5%) and 11 of 122 others (9.0%).
Most frequent camelCase names in failing suites: assertRaises (510), assertEqual (463), assertTrue (124), assertFalse (117), assertAlmostEqual (64), assertIsInstance (61).
Share failing the naming check, by model: gemma4 97.5%; nemotron-3.5-lightning 97.5%; qwen3.8 66.2%; gpt-oss 75.0%; qwen3.6 79.2%; llama3 97.5%; ministral-3 98.8%; phi4-mini 38.8%; mistral 98.8%.

## Final scores without code consistency (24d)
Code consistency removed from every task and the remaining dimension weights rescaled within the task; main dimensions only as in the paper.

| Model | published, run 1 | without_code_consistency, run 1 | main_dimensions_only, run 1 |
|---|---|---|---|
| gemma4 | 87.77 | 89.38 | 87.33 |
| nemotron-3.5-lightning | 87.08 | 87.16 | 84.80 |
| qwen3.8 | 85.42 | 85.54 | 83.01 |
| gpt-oss | 84.84 | 84.45 | 82.32 |
| qwen3.6 | 84.23 | 84.20 | 81.49 |
| llama3 | 77.05 | 72.85 | 69.12 |
| ministral-3 | 73.65 | 68.72 | 64.99 |
| phi4-mini | 68.31 | 61.15 | 56.57 |
| mistral | 57.40 | 48.01 | 41.77 |

Ranking identical to the published ranking in every run: published yes, without_code_consistency NO, main_dimensions_only NO.
gemma4 minus nemotron-3.5-lightning, difference and paired-bootstrap 95% interval (same resamples for every profile):
  run 1, published: 0.69 [-0.98, 2.63]
  run 1, without_code_consistency: 2.22 [0.28, 4.38]
  run 1, main_dimensions_only: 2.53 [0.31, 5.06]
  mean of 3 runs, published: 0.99 [-0.26, 2.32]
  mean of 3 runs, without_code_consistency: 2.72 [1.32, 4.22]
  mean of 3 runs, main_dimensions_only: 3.14 [1.52, 4.93]
Adjacent pairs whose interval excludes zero: run 1, published: 3 of 8; run 1, without_code_consistency: 4 of 8; run 1, main_dimensions_only: 4 of 8; mean of 3 runs, published: 4 of 8; mean of 3 runs, without_code_consistency: 4 of 8; mean of 3 runs, main_dimensions_only: 4 of 8.

## Translation: the dataset's own JavaScript versions (24e)
The dataset stores a JavaScript version of every translation record together with the output it prints. Under the evaluator's comparison rule that recorded output matches the expected output of the Python source on 19 of 30 records.
Records that fail: 2, 6, 8, 10, 18, 19, 21, 22, 25, 26, 27.
Records that no model passed in run 1: 2, 6, 8, 10, 18, 19, 21, 22, 25, 26, 27 (the same set).
Node v22.23.5 reproduces the recorded output on 30 of 30 records.

## Linting and vulnerabilities (24f)
Bug fixing, run 1: linting returns 1.0 with the note "no original code" for 277 of 277 scored outputs, including 22 on which pylint reported findings; vulnerabilities likewise for 277 of 277, including 1 with bandit findings.
Scores below 1 among outputs that pass the main dimension, run 1: bug_fixing linting 0 of 197; bug_fixing vulnerabilities 0 of 197; refactoring linting 3 of 120; refactoring vulnerabilities 0 of 120; translation linting 0 of 156; translation vulnerabilities 0 of 156.
Scored outputs with a vulnerability score below 1, per run: 0, 0, 0; with a linting score below 1: 22, 23, 30 (all in refactoring: yes).
Final-score points from the two dimensions where no comparison was performed: bug_fixing 2.25, translation 3.20 (total 5.45 for a model with no empty output on these tasks).

## Runtime analysis (24g)
Reference implementation timed against itself (reference control): score below 1.0 on 12 of 20 records; mean 0.992, minimum 0.963.
Model outputs that pass the functional check, run 1: 120; runtime score below 1.0 for 75; below the minimum of the reference against itself (0.963) for 25; mean 0.970, median 0.991.
Median time of one timed repetition of the reference workload: 1.0 to 8.5 microseconds across records and runs of the measurement (median 2.3).
Peak memory of the measured process: 12.2 to 13.8 MiB; the memory component is below 1.0 for 33 of 120 passing outputs.
Largest difference between the task means of functional correctness and runtime analysis, over the nine models: 0.036.

## Generated-test effectiveness (24h)
Scored suites, run 1: 661. Mutation detection equals 1.0 for 603 (mean 0.968; 0.94 to 0.98 by model). Validity: mean 0.843; 0.56 to 0.98 by model; equals 1.0 for 251.

## Answer format (24i)
Main-dimension failures in run 1 whose stored diagnostics report a syntax error: 67 (gemma4 1, nemotron-3.5-lightning 1, qwen3.8 1, gpt-oss 10, qwen3.6 1, ministral-3 2, phi4-mini 29, mistral 22). 48 of them are responses without a fenced code block, where the whole response was taken as code.
By task: code_generation 17, bug_fixing 7, refactoring 4, translation 12, test_generation 27.
If every one of those records had passed its main dimension (and runtime analysis, for refactoring): gemma4 +0.11; nemotron-3.5-lightning +0.56; qwen3.8 +0.11; gpt-oss +1.06; qwen3.6 +0.11; ministral-3 +0.67; phi4-mini +3.25; mistral +6.65. Ranking CHANGES.

## Spread of task scores across the nine models (24j)
code_generation mean 84.75, sample SD 12.67; bug_fixing mean 78.77, sample SD 17.72; refactoring mean 72.79, sample SD 14.24; translation mean 75.22, sample SD 5.05; test_generation mean 73.24, sample SD 13.11; code_review mean 79.85, sample SD 3.42.

## Process-exit calls in code-generation outputs (24k)
Outputs containing SystemExit, sys.exit, os._exit, exit(, quit( or os.abort: results/tok16384: 0 of 1476 (0 accepted); results/tok16384_run2: 0 of 1476 (0 accepted); results/tok16384_run3: 0 of 1476 (0 accepted); results/tok4096: 0 of 1476 (0 accepted).
Outputs referring to the test module (reference_tests, _facets_), sys.modules, importlib, __import__, builtins, atexit, os.kill, signal, subprocess, threading or ctypes: results/tok16384: 0; results/tok16384_run2: 0; results/tok16384_run3: 0; results/tok4096: 0.
