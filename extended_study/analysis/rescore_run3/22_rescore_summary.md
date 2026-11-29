# Re-scoring of the stored translation responses

Runs: results/tok16384_run3. Tools: @eslint/js 9.39.5, eslint 9.39.5, eslint-plugin-security 4.2.1, globals 14.0.0, node v22.23.4.
Seed 20261111, 10000 resamples (the same resampled records for all four conditions).

| Model | original: translation / final / rank | js_checks: translation / final / rank | value_match: translation / final / rank | both: translation / final / rank |
|---|---|---|---|---|
| gemma4 | 78.17 / 86.37 / 1 | 76.83 / 86.16 / 1 | 96.50 / 89.31 / 1 | 95.17 / 89.09 / 1 |
| qwen3.8 | 78.17 / 86.10 / 2 | 76.83 / 85.89 / 2 | 96.50 / 89.03 / 2 | 95.17 / 88.82 / 2 |
| nemotron-3.5-lightning | 77.00 / 84.71 / 3 | 75.67 / 84.50 / 3 | 95.33 / 87.64 / 3 | 94.00 / 87.43 / 3 |
| gpt-oss | 78.42 / 83.21 / 4 | 77.08 / 83.00 / 4 | 96.75 / 86.14 / 4 | 95.42 / 85.93 / 4 |
| qwen3.6 | 76.50 / 83.16 / 5 | 75.17 / 82.95 / 5 | 94.83 / 86.09 / 5 | 93.50 / 85.88 / 5 |
| llama3 | 71.00 / 75.91 / 6 | 69.33 / 75.65 / 6 | 86.00 / 78.31 / 6 | 84.33 / 78.05 / 6 |
| ministral-3 | 78.67 / 74.33 / 7 | 78.00 / 74.22 / 7 | 95.33 / 76.99 / 7 | 94.67 / 76.89 / 7 |
| phi4-mini | 76.50 / 67.64 / 8 | 75.17 / 67.43 / 8 | 88.17 / 69.51 / 8 | 86.83 / 69.29 / 8 |
| mistral | 67.83 / 59.53 / 9 | 62.50 / 58.67 / 9 | 72.83 / 60.33 / 9 | 67.50 / 59.47 / 9 |

js_checks: final-score change -0.85 to -0.11 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.
value_match: final-score change 0.80 to 2.93 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.
both: final-score change -0.05 to 2.72 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.

Adjacent pairs (original order) whose paired 95% interval excludes zero: original 3 of 8; js_checks 3 of 8; value_match 3 of 8; both 3 of 8.

ESLint messages by rule (all models): security/detect-object-injection 54, no-unused-vars 12, parse-error 11, no-undef 4, no-constant-condition 1.

gemma4: lint messages on 1 records (1 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
qwen3.8: lint messages on 1 records (1 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
nemotron-3.5-lightning: lint messages on 1 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 18 -> 29 of 30.
gpt-oss: lint messages on 1 records (3 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
qwen3.6: lint messages on 1 records (2 messages), security messages on 3 records (7), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 18 -> 29 of 30.
llama3: lint messages on 2 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 2, vulnerability score below 1 on 3; correctness passes 15 -> 24 of 30.
ministral-3: lint messages on 0 records (0 messages), security messages on 2 records (5), parse errors 0, lint score below 1 on 0, vulnerability score below 1 on 2; correctness passes 19 -> 29 of 30.
phi4-mini: lint messages on 2 records (3 messages), security messages on 2 records (4), parse errors 0, lint score below 1 on 2, vulnerability score below 1 on 2; correctness passes 18 -> 25 of 30.
mistral: lint messages on 13 records (14 messages), security messages on 3 records (8), parse errors 11, lint score below 1 on 13, vulnerability score below 1 on 3; correctness passes 14 -> 17 of 30.
