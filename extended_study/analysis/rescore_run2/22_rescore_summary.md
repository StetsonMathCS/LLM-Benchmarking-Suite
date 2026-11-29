# Re-scoring of the stored translation responses

Runs: results/tok16384_run2. Tools: @eslint/js 9.39.5, eslint 9.39.5, eslint-plugin-security 4.2.1, globals 14.0.0, node v22.23.4.
Seed 20261111, 10000 resamples (the same resampled records for all four conditions).

| Model | original: translation / final / rank | js_checks: translation / final / rank | value_match: translation / final / rank | both: translation / final / rank |
|---|---|---|---|---|
| gemma4 | 77.92 / 86.91 / 1 | 76.58 / 86.70 / 1 | 96.25 / 89.84 / 1 | 94.92 / 89.63 / 1 |
| nemotron-3.5-lightning | 76.75 / 86.28 / 2 | 75.42 / 86.06 / 2 | 95.08 / 89.21 / 2 | 93.75 / 89.00 / 2 |
| qwen3.8 | 78.17 / 84.98 / 3 | 76.83 / 84.77 / 3 | 96.50 / 87.91 / 3 | 95.17 / 87.70 / 3 |
| qwen3.6 | 78.17 / 84.53 / 4 | 76.83 / 84.32 / 4 | 96.50 / 87.46 / 4 | 95.17 / 87.25 / 4 |
| gpt-oss | 78.17 / 82.96 / 5 | 76.83 / 82.74 / 5 | 96.50 / 85.89 / 5 | 95.17 / 85.68 / 5 |
| llama3 | 71.25 / 76.62 / 6 | 69.25 / 76.30 / 6 | 86.25 / 79.02 / 6 | 84.25 / 78.70 / 6 |
| ministral-3 | 78.67 / 74.19 / 7 | 77.67 / 74.03 / 7 | 95.33 / 76.86 / 7 | 94.33 / 76.70 / 7 |
| phi4-mini | 74.58 / 66.45 / 8 | 73.25 / 66.24 / 8 | 87.92 / 68.58 / 8 | 86.58 / 68.37 / 8 |
| mistral | 68.58 / 58.41 / 9 | 64.25 / 57.72 / 9 | 76.92 / 59.75 / 9 | 72.58 / 59.05 / 9 |

js_checks: final-score change -0.69 to -0.16 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.
value_match: final-score change 1.33 to 2.93 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.
both: final-score change 0.64 to 2.72 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.

Adjacent pairs (original order) whose paired 95% interval excludes zero: original 3 of 8; js_checks 3 of 8; value_match 3 of 8; both 3 of 8.

ESLint messages by rule (all models): security/detect-object-injection 53, no-unused-vars 15, parse-error 9, no-undef 3.

gemma4: lint messages on 1 records (1 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
nemotron-3.5-lightning: lint messages on 1 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 18 -> 29 of 30.
qwen3.8: lint messages on 1 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
qwen3.6: lint messages on 1 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
gpt-oss: lint messages on 1 records (1 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
llama3: lint messages on 3 records (3 messages), security messages on 3 records (6), parse errors 1, lint score below 1 on 3, vulnerability score below 1 on 3; correctness passes 15 -> 24 of 30.
ministral-3: lint messages on 1 records (2 messages), security messages on 2 records (5), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 2; correctness passes 19 -> 29 of 30.
phi4-mini: lint messages on 2 records (3 messages), security messages on 2 records (5), parse errors 0, lint score below 1 on 2, vulnerability score below 1 on 2; correctness passes 17 -> 25 of 30.
mistral: lint messages on 10 records (11 messages), security messages on 3 records (7), parse errors 8, lint score below 1 on 10, vulnerability score below 1 on 3; correctness passes 14 -> 19 of 30.
