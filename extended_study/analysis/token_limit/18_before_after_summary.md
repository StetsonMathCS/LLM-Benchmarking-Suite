# 4,096-token limit  versus  16,384-token limit

- gemma4                   before 85.78        (hit limit 3, empty 3) | after 87.77        (hit limit 0, empty 0, not scored 0) | change +1.99
- nemotron-3.5-lightning   before 66.38        (hit limit 84, empty 68) | after 87.08        (hit limit 2, empty 2, not scored 0) | change +20.70
- qwen3.8                  before 83.95        (hit limit 5, empty 3) | after 85.42        (hit limit 0, empty 0, not scored 0) | change +1.48
- gpt-oss                  before 83.84        (hit limit 3, empty 1) | after 84.84        (hit limit 0, empty 0, not scored 0) | change +1.00
- qwen3.6                  before 53.83        (hit limit 166, empty 149) | after 84.23-85.16  (hit limit 0, empty 0, not scored 4) | change +30.40
- llama3                   before 76.34        (hit limit 0, empty 0) | after 77.05        (hit limit 0, empty 0, not scored 0) | change +0.71
- ministral-3              before 72.81        (hit limit 0, empty 0) | after 73.65-73.78  (hit limit 0, empty 0, not scored 1) | change +0.85
- phi4-mini                before 66.74-66.86  (hit limit 2, empty 0) | after 68.31        (hit limit 5, empty 0, not scored 0) | change +1.57
- mistral                  before 56.75        (hit limit 0, empty 0) | after 57.40        (hit limit 0, empty 0, not scored 0) | change +0.65

Models that hit the limit on 3 or fewer records before (gemma4, gpt-oss, llama3, ministral-3, phi4-mini, mistral): mean absolute change 1.13 points, largest 1.99.
