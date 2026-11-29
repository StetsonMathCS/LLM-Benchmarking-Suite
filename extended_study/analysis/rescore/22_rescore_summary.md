# Re-scoring of the stored translation responses

Runs: runs_tok16384. Tools: @eslint/js 9.39.5, eslint 9.39.5, eslint-plugin-security 4.2.1, globals 14.0.0, node v22.23.4.
Seed 20261111, 10000 resamples (the same resampled records for all four conditions).

| Model | original: translation / final / rank | js_checks: translation / final / rank | value_match: translation / final / rank | both: translation / final / rank |
|---|---|---|---|---|
| gemma4 | 78.17 / 87.77 / 1 | 76.83 / 87.56 / 1 | 96.50 / 90.71 / 1 | 95.17 / 90.49 / 1 |
| nemotron-3.5-lightning | 76.50 / 87.08 / 2 | 75.17 / 86.87 / 2 | 94.83 / 90.02 / 2 | 93.50 / 89.80 / 2 |
| qwen3.8 | 78.17 / 85.42 / 3 | 76.83 / 85.21 / 3 | 96.50 / 88.36 / 3 | 95.17 / 88.14 / 3 |
| gpt-oss | 78.17 / 84.84 / 4 | 76.83 / 84.62 / 4 | 96.50 / 87.77 / 4 | 95.17 / 87.56 / 4 |
| qwen3.6 | 76.00 / 84.23 / 5 | 74.67 / 84.01 / 5 | 94.33 / 87.16 / 5 | 93.00 / 86.95 / 5 |
| llama3 | 71.50 / 77.05 / 6 | 69.83 / 76.78 / 6 | 86.50 / 79.45 / 6 | 84.83 / 79.18 / 6 |
| ministral-3 | 78.67 / 73.65 / 7 | 77.67 / 73.49 / 7 | 95.33 / 76.32 / 7 | 94.33 / 76.16 / 7 |
| phi4-mini | 76.75 / 68.31 / 8 | 75.42 / 68.10 / 8 | 88.42 / 70.18 / 8 | 87.08 / 69.96 / 8 |
| mistral | 63.08 / 57.40 / 9 | 58.42 / 56.65 / 9 | 73.08 / 59.00 / 9 | 68.42 / 58.25 / 9 |

js_checks: final-score change -0.75 to -0.16 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.
value_match: final-score change 1.60 to 2.93 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.
both: final-score change 0.85 to 2.72 points; Kendall tau with the original ranking 1.000; models whose rank changes: none.

Adjacent pairs (original order) whose paired 95% interval excludes zero: original 3 of 8; js_checks 3 of 8; value_match 3 of 8; both 3 of 8.

ESLint messages by rule (all models): security/detect-object-injection 47, no-unused-vars 14, parse-error 12, no-constant-condition 1, no-undef 1.

gemma4: lint messages on 1 records (1 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
nemotron-3.5-lightning: lint messages on 1 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 18 -> 29 of 30.
qwen3.8: lint messages on 1 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
gpt-oss: lint messages on 1 records (3 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 19 -> 30 of 30.
qwen3.6: lint messages on 1 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 3; correctness passes 18 -> 29 of 30.
llama3: lint messages on 2 records (2 messages), security messages on 3 records (6), parse errors 0, lint score below 1 on 2, vulnerability score below 1 on 3; correctness passes 15 -> 24 of 30.
ministral-3: lint messages on 1 records (1 messages), security messages on 2 records (5), parse errors 0, lint score below 1 on 1, vulnerability score below 1 on 2; correctness passes 19 -> 29 of 30.
phi4-mini: lint messages on 3 records (3 messages), security messages on 1 records (1), parse errors 1, lint score below 1 on 3, vulnerability score below 1 on 1; correctness passes 18 -> 25 of 30.
mistral: lint messages on 12 records (12 messages), security messages on 2 records (5), parse errors 11, lint score below 1 on 12, vulnerability score below 1 on 2; correctness passes 11 -> 17 of 30.

Controls (translation score, %): control-echo 42.50 / 32.50 / 42.50 / 32.50; control-fixed_output 99.50 / 99.50 / 99.50 / 99.50 (original / js_checks / value_match / both).
