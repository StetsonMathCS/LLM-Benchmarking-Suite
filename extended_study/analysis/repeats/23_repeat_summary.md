# Repeated runs (3 runs of the same configuration)

Runs: runs_tok16384, results/tok16384_run2, results/tok16384_run3

| Model | Run 1 | Run 2 | Run 3 | Mean | SD | Range | Ranks | Run-1 bootstrap half-width |
|---|---|---|---|---|---|---|---|---|
| gemma4 | 87.77 | 86.91 | 86.37 | 87.02 | 0.71 | 1.40 | 1/1/1 | 2.52 |
| nemotron-3.5-lightning | 87.08 | 86.28 | 84.71 | 86.02 | 1.21 | 2.37 | 2/2/3 | 2.82 |
| qwen3.8 | 85.42 | 84.98 | 86.10 | 85.50 | 0.56 | 1.12 | 3/3/2 | 2.91 |
| gpt-oss | 84.84 | 82.96 | 83.21 | 83.67 | 1.02 | 1.88 | 4/5/4 | 2.81 |
| qwen3.6 | 84.23 | 84.53 | 83.16 | 83.97 | 0.72 | 1.37 | 5/4/5 | 3.21 |
| llama3 | 77.05 | 76.62 | 75.91 | 76.53 | 0.57 | 1.14 | 6/6/6 | 3.48 |
| ministral-3 | 73.65 | 74.19 | 74.33 | 74.06 | 0.36 | 0.67 | 7/7/7 | 3.67 |
| phi4-mini | 68.31 | 66.45 | 67.64 | 67.47 | 0.94 | 1.86 | 8/8/8 | 3.62 |
| mistral | 57.40 | 58.41 | 59.53 | 58.45 | 1.06 | 2.12 | 9/9/9 | 3.47 |

Sample SD across runs: 0.36 to 1.21 points (median 0.72); range 0.67 to 2.37 points.
Record-bootstrap half-width of run 1: 2.52 to 3.67 points.
Kendall tau between the rankings of pairs of runs: 0.944, 0.944, 0.889.
Models whose rank differs between runs: nemotron-3.5-lightning, qwen3.8, gpt-oss, qwen3.6.
Order by mean: gemma4 > nemotron-3.5-lightning > qwen3.8 > qwen3.6 > gpt-oss > llama3 > ministral-3 > phi4-mini > mistral.

Adjacent pairs by mean (difference of means; record-bootstrap interval of the run-averaged scores; runs won):
  gemma4 vs nemotron-3.5-lightning: 0.99 [-0.26, 2.32]; higher in 3 of 3 runs
  nemotron-3.5-lightning vs qwen3.8: 0.52 [-0.91, 1.92]; higher in 2 of 3 runs
  qwen3.8 vs qwen3.6: 1.53 [0.14, 3.02]; higher in 3 of 3 runs
  qwen3.6 vs gpt-oss: 0.31 [-1.85, 2.41]; higher in 1 of 3 runs
  gpt-oss vs llama3: 7.14 [4.56, 9.79]; higher in 3 of 3 runs
  llama3 vs ministral-3: 2.47 [-0.61, 5.56]; higher in 3 of 3 runs
  ministral-3 vs phi4-mini: 6.59 [3.97, 9.26]; higher in 3 of 3 runs
  phi4-mini vs mistral: 9.02 [5.76, 12.28]; higher in 3 of 3 runs

Mean between-run SD of task scores, by task: code_generation 0.82, bug_fixing 3.13, refactoring 3.58, translation 0.68, test_generation 1.23, code_review 0.51.
Records whose binary correctness outcome differs between runs: gemma4 1.2%, nemotron-3.5-lightning 9.0%, qwen3.8 3.3%, gpt-oss 13.9%, qwen3.6 7.8%, llama3 16.7%, ministral-3 10.6%, phi4-mini 26.1%, mistral 25.3%.
Unscored records per run: qwen3.6 4/4/4; ministral-3 1/0/0; mistral 0/0/1.
Responses stopped by the output limit per run: nemotron-3.5-lightning 2/0/2; qwen3.6 0/1/3; ministral-3 0/0/1; phi4-mini 5/2/2.

Score at the lower output limit against the runs at the higher limit:
  gemma4: 85.78 vs runs 86.37 to 87.77 (mean 87.02, mean minus lower-limit score 1.24): below all runs
  nemotron-3.5-lightning: 66.38 vs runs 84.71 to 87.08 (mean 86.02, mean minus lower-limit score 19.64): below all runs
  qwen3.8: 83.95 vs runs 84.98 to 86.10 (mean 85.50, mean minus lower-limit score 1.55): below all runs
  gpt-oss: 83.84 vs runs 82.96 to 84.84 (mean 83.67, mean minus lower-limit score -0.17): within the range of the runs
  qwen3.6: 53.83 vs runs 83.16 to 84.53 (mean 83.97, mean minus lower-limit score 30.15): below all runs
  llama3: 76.34 vs runs 75.91 to 77.05 (mean 76.53, mean minus lower-limit score 0.19): within the range of the runs
  ministral-3: 72.81 vs runs 73.65 to 74.33 (mean 74.06, mean minus lower-limit score 1.25): below all runs
  phi4-mini: 66.74 vs runs 66.45 to 68.31 (mean 67.47, mean minus lower-limit score 0.72): within the range of the runs
  mistral: 56.75 vs runs 57.40 to 59.53 (mean 58.45, mean minus lower-limit score 1.70): below all runs
