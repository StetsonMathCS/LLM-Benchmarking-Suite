# Strict scoring

Rules applied together: Correctness gate; Security removed; Translation compared as values; Unchanged input scores zero; Review rescaled to no-effort floor.
Regression check: with no rule applied the scorer reproduces every stored record composite (max diff 5.6e-17).
80 test-generation records share a humaneval problem with a code-generation record (same id and entry point); those pairs are resampled together.
reference control: 2 record(s) rejected for a similarity of 1.0000001 were counted as 1.0.

## Final scores (percent), all five rules
model                    original      rank   strict        95% interval     rank   change
gemma4                   87.77            1   82.98         [79.66, 85.95]      1    -4.79
nemotron-3.5-lightning   87.08            2   79.63         [75.82, 83.17]      2    -7.45
qwen3.8                  85.42            3   78.98         [75.27, 82.49]      3    -6.44
qwen3.6                  84.23--85.16     5   77.10--78.03  [72.98, 81.97]      4    -7.13
gpt-oss                  84.84            4   76.66         [73.06, 79.93]      5    -8.18
llama3                   77.05            6   62.91         [57.79, 67.74]      6   -14.14
ministral-3              73.65--73.78     7   59.09--59.24  [54.34, 63.92]      7   -14.57
phi4-mini                68.31            8   50.80         [45.69, 55.92]      8   -17.51
mistral                  57.40            9   34.73         [29.65, 40.05]      9   -22.67

## Strict without the review rule (four rules; review similarity on its original scale)
model                    strict-4      95% interval     rank   change
gemma4                   89.52         [86.46, 92.16]      1    +1.75
nemotron-3.5-lightning   87.88         [84.30, 91.12]      2    +0.80
qwen3.8                  86.21         [82.63, 89.53]      3    +0.79
gpt-oss                  85.53         [82.08, 88.67]      4    +0.70
qwen3.6                  84.21--85.14  [80.29, 88.89]      5    -0.02
llama3                   72.18         [67.17, 76.89]      6    -4.87
ministral-3              68.87--69.02  [64.14, 73.74]      7    -4.78
phi4-mini                59.12         [54.14, 64.12]      8    -9.19
mistral                  43.44         [38.51, 48.56]      9   -13.96
Kendall tau vs original: 1.000. Ranking reproduced exactly in 29.4% of resamples.
Adjacent pairs: gemma4 > nemotron-3.5-lightning 0.901; nemotron-3.5-lightning > qwen3.8 0.888; qwen3.8 > gpt-oss 0.686; gpt-oss > qwen3.6 0.756; qwen3.6 > llama3 1.000; llama3 > ministral-3 0.863; ministral-3 > phi4-mini 1.000; phi4-mini > mistral 1.000

Kendall tau, original vs strict ranking: 0.944.
Strict ranking reproduced exactly in 28.4% of bootstrap resamples; median tau 0.944.

## Adjacent pairs: probability the higher-ranked model really is higher
Strict:   gemma4 > nemotron-3.5-lightning 0.995; nemotron-3.5-lightning > qwen3.8 0.678; qwen3.8 > qwen3.6 0.897; qwen3.6 > gpt-oss 0.604; gpt-oss > llama3 1.000; llama3 > ministral-3 0.895; ministral-3 > phi4-mini 1.000; phi4-mini > mistral 1.000
Original: gemma4 > nemotron-3.5-lightning 0.763; nemotron-3.5-lightning > qwen3.8 0.954; qwen3.8 > gpt-oss 0.718; gpt-oss > qwen3.6 0.656; qwen3.6 > llama3 1.000; llama3 > ministral-3 0.949; ministral-3 > phi4-mini 0.999; phi4-mini > mistral 1.000

## One rule at a time (final score, percent; last row Kendall tau vs original)
model                        original         gate      no_vuln       values     identity review_floor      strict4       strict
gemma4                          87.77        83.85        87.22        90.71        87.77        81.23        89.52        82.98
nemotron-3.5-lightning          87.08        82.72        86.50        90.02        86.60        78.83        87.88        79.63
qwen3.8                         85.42        80.54        84.80        88.36        85.28        78.19        86.21        78.98
qwen3.6                         84.23        79.10        83.52        87.16        83.74        77.11        84.21        77.10
gpt-oss                         84.84        79.86        84.26        87.77        84.69        75.96        85.53        76.66
llama3                          77.05        67.57        76.19        79.45        77.05        67.77        72.18        62.91
ministral-3                     73.65        63.68        72.79        76.32        73.51        63.87        68.87        59.09
phi4-mini                       68.31        55.48        67.26        70.18        67.44        59.99        59.12        50.80
mistral                         57.40        40.46        55.87        59.00        57.11        48.69        43.44        34.73
tau vs original                 1.000        1.000        1.000        1.000        1.000        0.944        1.000        0.944

## Task means under strict scoring (percent)
model                       Code gen.   Bug fixing  Refactoring  Translation    Test gen.       Review
gemma4                           93.9         90.2         82.8         96.1         84.1         41.3
nemotron-3.5-lightning           94.8         87.0         78.9         93.1         87.6         24.9
qwen3.8                          93.6         87.0         73.4         96.1         75.7         34.7
qwen3.6                          92.0         83.7         63.9         92.5         82.5         36.1
gpt-oss                          88.8         90.0         78.5         96.1         76.5         19.0
llama3                           71.5         70.6         68.9         76.7         68.5         14.5
ministral-3                      67.4         57.6         59.7         93.3         58.2          9.1
phi4-mini                        56.5         32.1         58.4         80.6         45.3         24.3
mistral                          35.7         28.9         25.0         53.3         44.6         20.8

## Translation output re-check
translation: 96 output mismatches; 65 differ in whitespace or quote style only; 87 print the same value.
bug_fixing: 54 output mismatches; 0 differ in whitespace or quote style only; 0 print the same value.
refactoring: 7 output mismatches; 1 differ in whitespace or quote style only; 0 print the same value.
Only translation mismatches are re-credited. See 19d_output_recheck.csv for every case.

## Unchanged input
Model outputs identical to the input (same syntax tree): gpt-oss bug_fixing 1, ministral-3 bug_fixing 1, mistral bug_fixing 2, nemotron-3.5-lightning bug_fixing 1, phi4-mini bug_fixing 6, qwen3.6 bug_fixing 1, qwen3.8 bug_fixing 1.
Records where the unchanged input passes the correctness check: bug fixing 4 of 31 (15, 16, 19, 30); refactoring 12 of 20.

## Code review floor
Mean similarity of the generic review 0.606; of the code pasted back as a review 0.727; per-record floor (the higher of the two) 0.731.
Model review means: original 84.9, 79.9, 82.9, 83.5, 78.2, 76.4, 74.4, 79.8, 78.8; strict 41.3, 24.9, 34.7, 36.1, 19.0, 14.5, 9.1, 24.3, 20.8; strict with the generic review alone as floor 60.8, 48.2, 55.8, 57.3, 44.1, 39.7, 34.2, 47.8, 45.6.
Kendall tau vs original when only the generic review is the floor: 1.000.

## Controls (percent): original -> strict
echo            code_generation    35.85 ->    0.00 (review unscaled    0.00)   models below: 0 -> 0 
echo            bug_fixing         39.03 ->    0.00 (review unscaled    0.00)   models below: 0 -> 0 
echo            refactoring        69.23 ->    0.00 (review unscaled    0.00)   models below: 3 -> 0 
echo            translation        42.50 ->    0.00 (review unscaled    0.00)   models below: 0 -> 0 
echo            test_generation    21.77 ->    0.00 (review unscaled    0.00)   models below: 0 -> 0 
echo            code_review        72.74 ->    0.00 (review unscaled   72.74)   models below: 0 -> 0 
echo            FINAL              46.24 ->    0.00 (review unscaled   10.91)   models below: 0 -> 0 
fixed_output    bug_fixing         95.21 ->   94.95 (review unscaled   94.95)   models below: 9 -> 9 
fixed_output    translation        99.50 ->   99.44 (review unscaled   99.44)   models below: 9 -> 9 
generic_review  code_review        60.64 ->    0.00 (review unscaled   60.64)   models below: 0 -> 0 
reference       code_generation    94.96 ->   94.96 (review unscaled   94.96)   models below: 8 -> 9 
reference       bug_fixing         99.93 ->   99.93 (review unscaled   99.93)   models below: 9 -> 9 
reference       refactoring        99.39 ->   99.36 (review unscaled   99.36)   models below: 9 -> 9 
reference       test_generation    99.79 ->   99.79 (review unscaled   99.79)   models below: 9 -> 9 
reference       code_review       100.00 ->  100.00 (review unscaled  100.00)   models below: 9 -> 9 
