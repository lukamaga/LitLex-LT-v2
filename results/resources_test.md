# Resources on test

Every number is measured from the saved rows; nothing is estimated. All models run locally.

Hardware, read from results/run_config_test.json:

- machine: arm64
- cpu: Apple M3 Max
- memory: 64 GB
- os: macOS-14.5-arm64-arm-64bit

## Answers (models loaded before the first question)

| measure | dense | hybrid | source |
|---|---|---|---|
| questions with a model call | 50 of 50 | 50 of 50 | measured |
| prompt tokens, mean / max | 1561 / 2643 | 1639 / 2527 | measured |
| output tokens, mean / max | 252 / 495 | 256 / 542 | measured |
| generation time in s (prompt and output), median / max | 6.5 / 11.9 | 8.3 / 15.8 | measured |
| model call time in s, median / max | 6.7 / 12.2 | 8.5 / 16.1 | measured |
| model load time in s, median / max | 0.1 / 0.1 | 0.1 / 0.1 | measured |
| retrieval time in ms, median | 106 | 118 | measured |
| prompts that filled the context window | 0/50 (0%) | 0/50 (0%) | measured |

## Retrieval only (bge-m3 loaded, qwen3:8b not loaded)

| method | questions | median time per question | source |
|---|---|---|---|
| bm25 | 44 | 13.8 ms | measured |
| dense | 44 | 80.2 ms | measured |
| hybrid | 44 | 93.9 ms | measured |

## Closed-book references

| system | questions | seconds per question, median / max | output tokens, mean / max | source |
|---|---|---|---|---|
| closed | 44 | 1.6 / 3.3 | 63 / 134 | measured |
