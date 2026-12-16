# Judge prompts

The judge is the course's own script `judge_answers.py` from the lecture 8 materials, run without changes on `results/answers.json` and `results/chunks.json`:

```bash
python3 <course materials>/8_Lecture/demo/judge_answers.py results/answers.json results/chunks.json
```

Model: qwen3:8b through Ollama (the script's default), temperature 0, thinking off, at most 200 output tokens. It was run on the first-test answers of the dense system (`results/answers.json`) and of the hybrid system (`results/answers_hybrid.json`), both with the fine written by the model. The reports are `results/judge_report.json` and `results/judge_report_hybrid.json`. The judge is a side check: the scores in this project come from code against the gold labels, and the judge's verdicts are compared with a hand-rated sample.

The two prompts, copied from `8_Lecture/demo/rag_eval_lab.py` of the course materials. They were written for a student handbook and are used as they are.

## Reference judge

```text
You are grading an answer to a question about a student handbook.
Question: {question}
Reference answer (written by the course staff): {gold}
Candidate answer: {answer}

Compare the candidate with the reference. Reply with exactly one word:
CORRECT if the candidate states the same facts as the reference (extra correct detail is fine),
INCOMPLETE if it states part of the reference and nothing wrong,
WRONG if it contradicts the reference or states different facts,
REFUSAL if the candidate says the documents do not answer.
Verdict:
```

## Support judge

```text
You are checking whether an answer is supported by the passage it cites.
Passage: {passage}
Answer: {answer}

Is every factual claim in the answer stated in the passage? Reply with exactly one word: SUPPORTED or UNSUPPORTED.
Verdict:
```
