# FACETS post-hoc analysis

Models (9): gemma4, nemotron-3.5-lightning, qwen3.8, gpt-oss, qwen3.6, llama3, ministral-3, phi4-mini, mistral
Records per task: code_generation 164, bug_fixing 31, refactoring 20, translation 30, test_generation 80, code_review 20
NOTE: qwen3.6 has no stored result for bug_fixing record(s) 31; counted as not scored
NOTE: qwen3.6 has no stored result for test_generation record(s) 68, 69, 79; counted as not scored

## 1. Regression check
Final scores reproduced from stored records: yes, for every run that has an official score (largest per-record difference 5.6e-17).

## 1b. Records without an official score
These records are counted with the dimension scores that were recorded (zero where none). The upper figure assumes full marks on them.
- qwen3.6                  4 record(s) not scored: final between 84.23% and 85.16%
- ministral-3              1 record(s) not scored: final between 73.65% and 73.78%

## 2. Run configuration
Temperature recorded in manifests: provider default.
Samples per record: 1. Max tokens: 16384.
Evaluator versions: revised-v1. Scoring-profile hashes: 88e485d3.
Git commits: 1e0c2a06 (9 runs). Runs made with uncommitted changes: 9 of 9.

## 3. Uncertainty (paired bootstrap, 10000 resamples)
Clustering: 80 test-generation records share a HumanEval problem with a code-generation record (same id and entry point); those pairs are resampled together.
- gemma4                   87.77%  95% CI [85.09, 90.13]  rank 1 (range 1-2)  P(rank 1) = 0.762
- nemotron-3.5-lightning   87.08%  95% CI [84.16, 89.79]  rank 2 (range 1-3)  P(rank 1) = 0.237
- qwen3.8                  85.42%  95% CI [82.43, 88.25]  rank 3 (range 2-5)  P(rank 1) = 0.001
- gpt-oss                  84.84%  95% CI [81.92, 87.55]  rank 4 (range 3-5)  P(rank 1) = 0.001
- qwen3.6                  84.23%  95% CI [80.96, 87.38]  rank 5 (range 3-5)  P(rank 1) = 0.000
- llama3                   77.05%  95% CI [73.53, 80.49]  rank 6 (range 6-7)  P(rank 1) = 0.000
- ministral-3              73.65%  95% CI [69.95, 77.29]  rank 7 (range 6-7)  P(rank 1) = 0.000
- phi4-mini                68.31%  95% CI [64.69, 71.94]  rank 8 (range 8-8)  P(rank 1) = 0.000
- mistral                  57.40%  95% CI [54.05, 61.00]  rank 9 (range 9-9)  P(rank 1) = 0.000
Adjacent pairs in the published order that the bootstrap does not separate at 95%:
- gemma4 over nemotron-3.5-lightning: P = 0.763
- qwen3.8 over gpt-oss: P = 0.718
- gpt-oss over qwen3.6: P = 0.656
- llama3 over ministral-3: P = 0.949

## 4. Does the composite change the ranking?
- equal_task_weights   Kendall tau 1.000; rank changes: none
- core_only            Kendall tau 1.000; rank changes: none
- gated                Kendall tau 1.000; rank changes: none
- without_RA           Kendall tau 1.000; rank changes: none
- without_CC           Kendall tau 1.000; rank changes: none
- without_Lint         Kendall tau 1.000; rank changes: none
- without_Vuln         Kendall tau 1.000; rank changes: none
- without_SS           Kendall tau 1.000; rank changes: none

## 5. Weight sensitivity (10000 draws per scenario)
- task_weights_perturbed                 mean Kendall tau 0.982; identical ranking in 70.1% of draws; published top model stays first in 96.8%
- task_and_dimension_weights_perturbed   mean Kendall tau 0.979; identical ranking in 66.2% of draws; published top model stays first in 93.9%
- uniform_random_weights                 mean Kendall tau 0.817; identical ranking in 8.2% of draws; published top model stays first in 50.7%

## 6. What the quality dimensions flag among functionally correct outputs (all models pooled)
- code_generation  CC     252 of 1175 correct outputs score below 1.0 (21.4%)
- bug_fixing       CC       3 of  197 correct outputs score below 1.0 (1.5%)
- bug_fixing       Lint     0 of  197 correct outputs score below 1.0 (0.0%)
- bug_fixing       Vuln     0 of  197 correct outputs score below 1.0 (0.0%)
- bug_fixing       SS     184 of  197 correct outputs score below 1.0 (93.4%)
- refactoring      CC      13 of  120 correct outputs score below 1.0 (10.8%)
- refactoring      Lint     3 of  120 correct outputs score below 1.0 (2.5%)
- refactoring      Vuln     0 of  120 correct outputs score below 1.0 (0.0%)
- refactoring      RA      75 of  120 correct outputs score below 1.0 (62.5%)
- translation      CC      87 of  156 correct outputs score below 1.0 (55.8%)
- translation      Lint     0 of  156 correct outputs score below 1.0 (0.0%)
- translation      Vuln     0 of  156 correct outputs score below 1.0 (0.0%)

## 7. Composite credit awarded to non-empty outputs that fail the task (all models pooled)
- code_generation   300 failing outputs, mean composite 0.374, maximum 0.400
- bug_fixing         81 failing outputs, mean composite 0.288, maximum 0.300
- refactoring        60 failing outputs, mean composite 0.217, maximum 0.250
- translation       114 failing outputs, mean composite 0.471, maximum 0.500

## 8. Outcome by cause (all tasks)
- gemma4                   pass 326, failed_reference_checks 1, runtime_error 2, wrong_output 15, invalid_tests 1
- nemotron-3.5-lightning   pass 321, empty_at_token_limit 2, failed_reference_checks 4, runtime_error 4, wrong_output 14
- qwen3.8                  pass 311, tests_detect_nothing 3, crashed_before_checks 1, failed_reference_checks 3, runtime_error 5, wrong_output 15, invalid_tests 7
- gpt-oss                  pass 308, timeout 1, crashed_before_checks 6, failed_reference_checks 6, runtime_error 4, wrong_output 13, invalid_tests 7
- qwen3.6                  pass 311, crashed_before_checks 1, failed_reference_checks 6, runtime_error 6, wrong_output 16, invalid_tests 1, not_scored 4
- llama3                   pass 267, timeout 1, crashed_before_checks 7, failed_reference_checks 38, runtime_error 9, wrong_output 21, invalid_tests 2
- ministral-3              pass 253, timeout 2, failed_reference_checks 53, runtime_error 12, wrong_output 18, invalid_tests 7
- phi4-mini                pass 211, truncated_nonempty 5, timeout 2, crashed_before_checks 15, failed_reference_checks 55, runtime_error 16, wrong_output 23, invalid_tests 18
- mistral                  pass 176, tests_detect_nothing 2, timeout 2, crashed_before_checks 5, failed_reference_checks 97, runtime_error 33, wrong_output 22, invalid_tests 8

## 9. Token limit and empty outputs
- gemma4                   hit the token limit on   0 of 345 records (0.0%); empty output on   0; median completion 1005 tokens
- nemotron-3.5-lightning   hit the token limit on   2 of 345 records (0.6%); empty output on   2; median completion 2380 tokens
- qwen3.8                  hit the token limit on   0 of 345 records (0.0%); empty output on   0; median completion 847 tokens
- gpt-oss                  hit the token limit on   0 of 345 records (0.0%); empty output on   0; median completion 558 tokens
- qwen3.6                  hit the token limit on   0 of 345 records (0.0%); empty output on   0; median completion 3848 tokens
- llama3                   hit the token limit on   0 of 345 records (0.0%); empty output on   0; median completion 98 tokens
- ministral-3              hit the token limit on   0 of 345 records (0.0%); empty output on   0; median completion 116 tokens
- phi4-mini                hit the token limit on   5 of 345 records (1.5%); empty output on   0; median completion 133 tokens
- mistral                  hit the token limit on   0 of 345 records (0.0%); empty output on   0; median completion 303 tokens

## 10. Output mismatches that are formatting only (whitespace or quote characters)
- bug_fixing       0 of 54 output mismatches across all models (0.0%)
- refactoring      1 of 7 output mismatches across all models (14.3%)
- translation      65 of 96 output mismatches across all models (67.7%)

## 11. Diagnostic: scores when empty outputs are set aside (not a replacement ranking)
Records on which no model returned an empty output: code_generation 163/164, bug_fixing 30/31, refactoring 20/20, translation 30/30, test_generation 80/80, code_review 20/20
- gemma4                   published 87.77% (rank 1) | excluding its own empty outputs 87.77% (rank 1) | common records 87.85% (rank 1)
- nemotron-3.5-lightning   published 87.08% (rank 2) | excluding its own empty outputs 87.70% (rank 2) | common records 87.70% (rank 2)
- qwen3.8                  published 85.42% (rank 3) | excluding its own empty outputs 85.42% (rank 3) | common records 85.47% (rank 3)
- gpt-oss                  published 84.84% (rank 4) | excluding its own empty outputs 84.84% (rank 4) | common records 84.91% (rank 4)
- qwen3.6                  published 84.23% (rank 5) | excluding its own empty outputs 84.23% (rank 5) | common records 84.29% (rank 5)
- llama3                   published 77.05% (rank 6) | excluding its own empty outputs 77.05% (rank 6) | common records 77.02% (rank 6)
- ministral-3              published 73.65% (rank 7) | excluding its own empty outputs 73.65% (rank 7) | common records 73.57% (rank 7)
- phi4-mini                published 68.31% (rank 8) | excluding its own empty outputs 68.31% (rank 8) | common records 68.48% (rank 8)
- mistral                  published 57.40% (rank 9) | excluding its own empty outputs 57.40% (rank 9) | common records 57.18% (rank 9)

## 12. Spread of each dimension across models (range of model means; share of non-empty records scoring exactly 1.0)
- code_generation  RTS   weight 0.60  range 0.622 (0.372 to 0.994)  at 1.0: 79.7%
- code_generation  CC    weight 0.40  range 0.120 (0.862 to 0.982)  at 1.0: 79.5%
- bug_fixing       FC    weight 0.70  range 0.613 (0.290 to 0.903)  at 1.0: 70.9%
- bug_fixing       CC    weight 0.10  range 0.032 (0.968 to 1.000)  at 1.0: 98.2%
- bug_fixing       Lint  weight 0.10  range 0.032 (0.968 to 1.000)  at 1.0: 99.6%
- bug_fixing       Vuln  weight 0.05  range 0.032 (0.968 to 1.000)  at 1.0: 99.6%
- bug_fixing       SS    weight 0.05  range 0.235 (0.734 to 0.969)  at 1.0: 9.7%
- refactoring      FC    weight 0.40  range 0.600 (0.250 to 0.850)  at 1.0: 66.7%
- refactoring      RA    weight 0.35  range 0.566 (0.249 to 0.814)  at 1.0: 25.0%
- refactoring      CC    weight 0.10  range 0.067 (0.933 to 1.000)  at 1.0: 90.0%
- refactoring      Lint  weight 0.10  range 0.400 (0.600 to 1.000)  at 1.0: 87.8%
- refactoring      Vuln  weight 0.05  range 0.000 (1.000 to 1.000)  at 1.0: 100.0%
- translation      FC    weight 0.50  range 0.267 (0.367 to 0.633)  at 1.0: 57.8%
- translation      CC    weight 0.30  range 0.075 (0.825 to 0.900)  at 1.0: 51.8%
- translation      Lint  weight 0.10  range 0.000 (1.000 to 1.000)  at 1.0: 100.0%
- translation      Vuln  weight 0.10  range 0.000 (1.000 to 1.000)  at 1.0: 100.0%
- test_generation  GTE   weight 0.75  range 0.483 (0.474 to 0.958)  at 1.0: 32.5%
- test_generation  CC    weight 0.25  range 0.242 (0.567 to 0.808)  at 1.0: 14.7%
- code_review      RRS   weight 1.00  range 0.105 (0.744 to 0.849)  at 1.0: 0.0%
