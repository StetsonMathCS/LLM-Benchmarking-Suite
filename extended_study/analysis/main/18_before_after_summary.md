# 4,096-token limit  versus  16,384-token limit

- gemma4                   before 83.54        (hit limit 11, empty 7) | after 87.77        (hit limit 0, empty 0, not scored 0) | change +4.23
- nemotron-3.5-lightning   before 68.17        (hit limit 80, empty 71) | after 87.08        (hit limit 2, empty 2, not scored 0) | change +18.91
- qwen3.8                  before 85.68        (hit limit 3, empty 2) | after 85.42        (hit limit 0, empty 0, not scored 0) | change -0.26
- gpt-oss                  before 84.53        (hit limit 2, empty 1) | after 84.84        (hit limit 0, empty 0, not scored 0) | change +0.31
- qwen3.6                  before 57.41        (hit limit 153, empty 139) | after 84.23-85.16  (hit limit 0, empty 0, not scored 4) | change +26.81
- llama3                   before 77.70        (hit limit 0, empty 0) | after 77.05        (hit limit 0, empty 0, not scored 0) | change -0.65
- ministral-3              before 73.52        (hit limit 0, empty 0) | after 73.65-73.78  (hit limit 0, empty 0, not scored 1) | change +0.13
- phi4-mini                before 68.70        (hit limit 3, empty 0) | after 68.31        (hit limit 5, empty 0, not scored 0) | change -0.39
- mistral                  before 56.09        (hit limit 1, empty 0) | after 57.40        (hit limit 0, empty 0, not scored 0) | change +1.31

Models that hit the limit on 3 or fewer records before (qwen3.8, gpt-oss, llama3, ministral-3, phi4-mini, mistral): mean absolute change 0.51 points, largest 1.31.
