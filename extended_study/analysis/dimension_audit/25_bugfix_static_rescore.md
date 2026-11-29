# Bug-fixing static checks re-scored with the original program supplied

Counts come from the stored results. The count for each original program is the count stored for the
unchanged-input control. The comparison formulas are those of the audited implementation.

Original programs: 31. With a pylint count above zero: 1 (counts 4). With a bandit count above zero: 0.

## Run 1 (results/tok16384)

| model | outputs scored | lint: with findings | lint: below 1 | vuln: with findings | vuln: below 1 | bug fixing before | after | final before | after | change | rank before | after |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma4 | 31 | 1 | 0 | 0 | 0 | 93.01 | 93.01 | 87.77 | 87.77 | +0.000 | 1 | 1 |
| nemotron-3.5-lightning | 30 | 0 | 0 | 0 | 0 | 92.08 | 92.08 | 87.08 | 87.08 | +0.000 | 2 | 2 |
| qwen3.8 | 31 | 1 | 0 | 0 | 0 | 90.81 | 90.81 | 85.42 | 85.42 | +0.000 | 3 | 3 |
| gpt-oss | 31 | 1 | 1 | 0 | 0 | 92.84 | 92.52 | 84.84 | 84.79 | -0.048 | 4 | 4 |
| qwen3.6 | 30 | 1 | 0 | 0 | 0 | 89.81 | 89.81 | 84.23 | 84.23 | +0.000 | 5 | 5 |
| llama3 | 31 | 1 | 0 | 0 | 0 | 79.17 | 79.17 | 77.05 | 77.05 | +0.000 | 6 | 6 |
| ministral-3 | 31 | 7 | 6 | 0 | 0 | 69.94 | 68.00 | 73.65 | 73.36 | -0.290 | 7 | 7 |
| phi4-mini | 31 | 1 | 0 | 0 | 0 | 52.25 | 52.25 | 68.31 | 68.31 | +0.000 | 8 | 8 |
| mistral | 31 | 9 | 9 | 1 | 1 | 48.99 | 46.17 | 57.40 | 56.98 | -0.423 | 9 | 9 |

Outputs scored: 277. Lint: 22 with a count above zero, 16 scored below 1 once the original is supplied. Vulnerabilities: 1 with a count above zero, 1 below 1.
Largest change in a final score: 0.423 points. Ranks changed: no.

| adjacent pair | stored gap [95% interval] | re-scored gap [95% interval] |
|---|---|---|
| gemma4 over nemotron-3.5-lightning | 0.69 [-0.98, 2.63] | 0.69 [-0.98, 2.63] |
| nemotron-3.5-lightning over qwen3.8 | 1.66 [-0.25, 3.72] | 1.66 [-0.25, 3.72] |
| qwen3.8 over gpt-oss | 0.59 [-1.59, 2.65] | 0.64 [-1.55, 2.69] |
| gpt-oss over qwen3.6 | 0.61 [-2.03, 3.46] | 0.56 [-2.09, 3.40] |
| qwen3.6 over llama3 | 7.18 [3.93, 10.50] | 7.18 [3.93, 10.50] |
| llama3 over ministral-3 | 3.40 [-0.73, 7.45] | 3.69 [-0.44, 7.76] |
| ministral-3 over phi4-mini | 5.34 [2.16, 8.75] | 5.05 [1.87, 8.45] |
| phi4-mini over mistral | 10.91 [7.33, 14.56] | 11.33 [7.72, 15.03] |

## Run 2 (results/tok16384_run2)

| model | outputs scored | lint: with findings | lint: below 1 | vuln: with findings | vuln: below 1 | bug fixing before | after | final before | after | change | rank before | after |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma4 | 31 | 1 | 0 | 0 | 0 | 95.34 | 95.34 | 86.91 | 86.91 | +0.000 | 1 | 1 |
| nemotron-3.5-lightning | 31 | 0 | 0 | 0 | 0 | 93.04 | 93.04 | 86.28 | 86.28 | +0.000 | 2 | 2 |
| qwen3.8 | 31 | 1 | 0 | 0 | 0 | 88.58 | 88.58 | 84.98 | 84.98 | +0.000 | 3 | 3 |
| qwen3.6 | 30 | 0 | 0 | 0 | 0 | 89.79 | 89.79 | 84.53 | 84.53 | +0.000 | 4 | 4 |
| gpt-oss | 31 | 5 | 5 | 0 | 0 | 87.64 | 86.03 | 82.96 | 82.71 | -0.242 | 5 | 5 |
| llama3 | 31 | 1 | 0 | 0 | 0 | 83.78 | 83.78 | 76.62 | 76.62 | +0.000 | 6 | 6 |
| ministral-3 | 31 | 4 | 3 | 0 | 0 | 67.41 | 66.45 | 74.19 | 74.05 | -0.145 | 7 | 7 |
| phi4-mini | 31 | 2 | 1 | 0 | 0 | 45.22 | 44.90 | 66.45 | 66.40 | -0.048 | 8 | 8 |
| mistral | 31 | 7 | 6 | 1 | 1 | 51.20 | 49.10 | 58.41 | 58.10 | -0.315 | 9 | 9 |

Outputs scored: 278. Lint: 21 with a count above zero, 15 scored below 1 once the original is supplied. Vulnerabilities: 1 with a count above zero, 1 below 1.
Largest change in a final score: 0.315 points. Ranks changed: no.

| adjacent pair | stored gap [95% interval] | re-scored gap [95% interval] |
|---|---|---|
| gemma4 over nemotron-3.5-lightning | 0.63 [-0.85, 2.19] | 0.63 [-0.85, 2.19] |
| nemotron-3.5-lightning over qwen3.8 | 1.30 [-0.46, 3.06] | 1.30 [-0.46, 3.06] |
| qwen3.8 over qwen3.6 | 0.45 [-1.56, 2.75] | 0.45 [-1.56, 2.75] |
| qwen3.6 over gpt-oss | 1.58 [-1.43, 4.50] | 1.82 [-1.22, 4.82] |
| gpt-oss over llama3 | 6.34 [3.72, 9.05] | 6.10 [3.37, 8.87] |
| llama3 over ministral-3 | 2.42 [-1.14, 5.98] | 2.57 [-1.03, 6.17] |
| ministral-3 over phi4-mini | 7.74 [4.76, 10.86] | 7.65 [4.65, 10.79] |
| phi4-mini over mistral | 8.04 [3.99, 12.26] | 8.30 [4.22, 12.54] |

## Run 3 (results/tok16384_run3)

| model | outputs scored | lint: with findings | lint: below 1 | vuln: with findings | vuln: below 1 | bug fixing before | after | final before | after | change | rank before | after |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemma4 | 31 | 1 | 0 | 0 | 0 | 93.00 | 93.00 | 86.37 | 86.37 | +0.000 | 1 | 1 |
| qwen3.8 | 31 | 1 | 0 | 0 | 0 | 90.78 | 90.78 | 86.10 | 86.10 | +0.000 | 2 | 2 |
| nemotron-3.5-lightning | 29 | 1 | 0 | 0 | 0 | 86.60 | 86.60 | 84.71 | 84.71 | +0.000 | 3 | 3 |
| gpt-oss | 31 | 1 | 1 | 0 | 0 | 83.53 | 83.21 | 83.21 | 83.16 | -0.048 | 4 | 5 |
| qwen3.6 | 29 | 0 | 0 | 0 | 0 | 82.07 | 82.07 | 83.16 | 83.16 | +0.000 | 5 | 4 |
| llama3 | 31 | 1 | 0 | 1 | 1 | 83.82 | 83.66 | 75.91 | 75.89 | -0.024 | 6 | 6 |
| ministral-3 | 31 | 5 | 4 | 0 | 0 | 72.31 | 71.02 | 74.33 | 74.13 | -0.194 | 7 | 7 |
| phi4-mini | 31 | 4 | 3 | 0 | 0 | 56.52 | 55.55 | 67.64 | 67.49 | -0.145 | 8 | 8 |
| mistral | 31 | 8 | 8 | 1 | 1 | 53.29 | 50.79 | 59.53 | 59.15 | -0.375 | 9 | 9 |

Outputs scored: 275. Lint: 22 with a count above zero, 16 scored below 1 once the original is supplied. Vulnerabilities: 2 with a count above zero, 2 below 1.
Largest change in a final score: 0.375 points. Ranks changed: yes.

| adjacent pair | stored gap [95% interval] | re-scored gap [95% interval] |
|---|---|---|
| gemma4 over qwen3.8 | 0.28 [-1.07, 1.57] | 0.28 [-1.07, 1.57] |
| qwen3.8 over nemotron-3.5-lightning | 1.39 [-0.83, 3.84] | 1.39 [-0.83, 3.84] |
| nemotron-3.5-lightning over gpt-oss | 1.50 [-1.06, 3.88] | 1.55 [-1.03, 3.98] |
| gpt-oss over qwen3.6 | 0.05 [-2.56, 2.69] | -0.00 [-2.62, 2.67] |
| qwen3.6 over llama3 | 7.25 [3.79, 10.97] | 7.27 [3.81, 10.99] |
| llama3 over ministral-3 | 1.59 [-1.78, 5.02] | 1.76 [-1.61, 5.21] |
| ministral-3 over phi4-mini | 6.69 [3.09, 10.45] | 6.64 [3.05, 10.39] |
| phi4-mini over mistral | 8.11 [3.67, 12.41] | 8.34 [3.77, 12.71] |

Largest change in any final score across the runs: 0.423 points.
