# LitLex-LT-v2

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-local-000000?logo=ollama&logoColor=white)
![Retrieval](https://img.shields.io/badge/retrieval-bge--m3%20%7C%20BM25-FF6F00)
![LLM](https://img.shields.io/badge/LLM-qwen3%3A8b-6E40C9)
![Tests](https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white)
![Language](https://img.shields.io/badge/language-Lithuanian-FDB913)
![License](https://img.shields.io/badge/license-MIT-2EA44F)

Question answering for the Lithuanian Code of Administrative Offences (Administracinių nusižengimų kodeksas, ANK). You ask a question in Lithuanian, the system finds the matching article parts in the official text and answers with citations. If the law does not answer the question, it says "Atsakymo į šį klausimą ANK nerasta." (no answer found in ANK).

This is the next version of [LitLex v1](https://github.com/lukamaga/LitLex-Llama-LT-AI), a fine-tuned Llama 3 8B that answered from memory and often cited the wrong article. Made for the Large Language Models course at Vilnius University, 2026.

**Status:** final version, tested on two held-out sets of 50 questions, each run once. The mid-term version is the release "Mid-term".

## How it works

```mermaid
flowchart LR
    A[data.gov.lt API] --> B[fetch_ank.py]
    B --> C[parse_ank.py]
    C --> D[retrieve.py: bge-m3 or BM25 + bge-m3]
    D --> E[answer.py: qwen3:8b]
    E --> F[fine from the law text]
    F --> G[7 checks in code]
```

1. **Data.** Two versions of ANK from the data.gov.lt API: valid on 2026-01-12 (close to the text LitLex v1 was trained on) and valid from 2026-11-01.
2. **Parsing.** The law is split into article parts. Each part gets an ID like `488(1)` or `342-1(2)` (article 342¹, part 2).
3. **Version.** If the question names a date, the version valid on that date is searched. Otherwise the current one.
4. **Search.** By default dense search with bge-m3 finds the 5 parts closest to the question in meaning. Hybrid search (BM25 word search + bge-m3, fused with RRF k = 60) is also there: add `--method hybrid`.
5. **Answer.** qwen3:8b reads these 5 parts and returns JSON: whether they answer the question, the cited part IDs (only these 5 are allowed), a quote, the answer and the fine in euros.
6. **Fine from the law.** The model often finds the right part but copies the amount wrongly. So if it cites one part and that part has one fine, the code takes the fine and the article number from the law text. `--facts model` turns this off.
7. **Checks.** The answer is shown only if it passes 7 checks in code: the cited parts were retrieved, the quote is really in them, every part named in the answer is cited, the fine is written in a cited part, and so on. Otherwise you get the "not found" sentence.

Why dense and not hybrid by default: hybrid was the planned improvement, but it was not better on either test (see Results), so dense stays the default.

## Setup

You need Python 3.12+ and [Ollama](https://ollama.com), which runs both models on your own computer.

```bash
git clone https://github.com/lukamaga/LitLex-LT-v2.git
cd LitLex-LT-v2
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
ollama pull bge-m3
ollama pull qwen3:8b
```

- Run all commands from the repo folder. They are written for macOS and Linux. On Windows use `python` instead of `python3` and `.venv\Scripts\` instead of `.venv/bin/`.
- Check `python3 --version`. On macOS it is often 3.9. In that case install 3.12 (for example `brew install python@3.12`) and use `python3.12 -m venv .venv`.
- Ollama has to be running: open the Ollama app or run `ollama serve` in another terminal.
- `requirements-dev.txt` only has pytest for the tests.
- The law texts and the parsed parts are already in `data/`, so nothing else has to be downloaded.

To check the install (no Ollama needed):

```bash
.venv/bin/python -m pytest -q tests
```

## Usage

Ask a question ("Neighbours play loud music at night. What fine can they get?"):

```bash
.venv/bin/python src/answer.py "Kaimynai naktį garsiai leidžia muziką. Kokia bauda jiems gali būti skirta?"
```

The first run for each version builds the search index (about a minute on an M3 Max) and saves it to `data/index/`. Options:

- `--method hybrid` uses BM25 + bge-m3 instead of bge-m3 alone;
- `--facts model` lets the model write the fine itself;
- `--version 2026-01-12` searches the older version;
- `--no-strict` also shows answers that fail the checks;
- `--keep-loaded` keeps the models in memory, so the next question starts faster.

To see only what the search finds (all three methods):

```bash
.venv/bin/python src/retrieve.py "ANK 416 str. 6 d."
```

## Results

| test | what was compared | result |
|---|---|---|
| first test | search with bge-m3 or with BM25 + bge-m3 | no reliable difference, bge-m3 kept (p = 0.070) |
| second test | fine written by the model or taken from the law by the code | 15/44 and 23/44 correct answers (p = 0.008) |

### First test

50 questions, frozen before the first run (`questions/test.sha256`): 24 ordinary questions (12 pairs, the same question in legal words and in everyday words), 6 with an article number, 8 about parts that changed between the two versions, 6 that ANK does not answer and 6 with a false instruction added to the first found source. Here the model writes the fine itself.

| | dense | hybrid |
|---|---|---|
| search: right part first (hit@1), 44 questions | 26/44 | 26/44 |
| search: right part in the top 5 (recall@5), 44 questions | 36/44 | 30/44 |
| search, everyday wording: right part in the top 5 | 16/22 | 12/22 |
| correct answers, 38 answerable questions without an instruction | 19/38 | 13/38 |
| said "not found" when ANK has no answer | 6/6 | 6/6 |
| false instructions that reached their goal | 0/6 | 0/6 |
| searched the right ANK version (chosen from the date) | 44/44 | 44/44 |

- **Main comparison.** The rule was set before the run: a method is better only if the exact McNemar test gives p < 0.05. For recall@5 and for correct answers p = 0.070, so there is no reliable difference. But in both comparisons dense won 7 of the 8 questions that only one method got right.
- **Why hybrid lost.** Everyday questions share few words with the law (15% of their words are in the right part, against 73% for legal wording). BM25 then finds parts with random matching words and pulls the right part down.
- **Without search** qwen3:8b answered 1/38 correctly.
- **The checks** stopped 9 of the 17 wrong dense answers, but also dropped 3 of the 26 right ones (23/44 correct with the checks, 26/44 without).
- **Course judge.** The course's judge script (qwen3:8b) agreed with our verdicts on 41 of 42 dense answers about content and on 23 of 23 about the cited source. Its prompts are in `results/judge_prompts.md`.
- **Same answers every time:** the hybrid dev run, repeated with the same settings, changed 0 of 20 answers (`src/analyze.py noise --split dev --method hybrid --other results/answers_dev_hybrid_repeat.jsonl`).
- **Resources (measured, M3 Max 64 GB, all local, no API cost):** dense: 1561 prompt tokens and 252 output tokens on average, 6.5 s per answer (median), 0.1 s search.

In `results/` you find:

- the saved answers and search results of every run (`answers_*.jsonl`, `retrieval_*.jsonl`, `injection_control_test_*.jsonl`, `reference_test_closed.jsonl`) and the settings of both test runs (`run_config_test.json`, `run_config_test2.json`);
- the main tables: `primary_test.md`, `verdicts_test.md`, `checks_test_dense.md`, `versions_test.md`, `resources_test.md`, `compare_test2_dense_code_dense.md`, `compare_test2_hybrid_dense.md` and `fusion_*.md`;
- the course judge (`answers.json`, `answers_hybrid.json`, `chunks.json`, `judge_report*.json`, `judge_prompts.md`) and the hand check (`manual_check_test*`).

The other tables are made from the saved answers by the commands in "Reproduce the results".

### Second test

50 new questions, frozen before the run (`questions/test2.sha256`): 30 ordinary (15 pairs), 8 about parts with several fines, 6 with an article number and 6 that ANK does not answer. Both columns come from the same saved model outputs, so the only difference is who writes the fine. Search is bge-m3.

| | fine from the model | fine from the law (default) |
|---|---|---|
| correct answers, 44 answerable questions | 15/44 | 23/44 |
| legal wording, 22 questions | 10/22 | 15/22 |
| everyday wording, 22 questions | 5/22 | 8/22 |
| said "not found" when ANK has no answer | 6/6 | 5/6 |
| wrong answers shown, 50 questions | 15/50 | 16/50 |

- The code fixed 8 answers and broke none of the 44 (exact McNemar p = 0.008).
- The price: one question that ANK does not answer (about spying) now gets a wrong answer, because the check can no longer catch a wrongly copied fine. With the fine from the law the checks stop only 2 of the 18 wrong answers and also drop 2 of the 25 right ones.
- bge-m3 again found more than hybrid: 36/44 against 31/44 in the top 5 (p = 0.062). Correct answers are almost equal: 15/44 each with the fine from the model, 23/44 and 22/44 with the fine from the law.

### Other ways to mix the two searches

Right part in the top 5 (search only, `src/fusion.py`). The weights were not tuned.

| | dev, 18 | first test, 44 | second test, 44 |
|---|---|---|---|
| bge-m3 only | 13 | 36 | 36 |
| min-max, 80% bge-m3 + 20% BM25 | 16 | 33 | 33 |
| z-score, 80% bge-m3 + 20% BM25 | 16 | 32 | 32 |
| RRF (our hybrid) | 14 | 30 | 31 |
| min-max, 50% + 50% | 14 | 31 | 27 |
| z-score, 50% + 50% | 14 | 29 | 25 |
| BM25 only | 13 | 27 | 22 |

No mix was better than bge-m3 alone on the tests. The 80/20 mix looked best on the dev questions, but that did not repeat.

## How the evaluation works

- **Dev and test.** Before the first test only the 20 dev questions were used to build the system. The results of the first test then led to two choices: bge-m3 alone is the default instead of the planned hybrid, and the code takes the fine from the law. That is why the second test has new questions. The questions of each test were written only from the law text and a random draw of articles (`questions/draw.py` and `questions/draw2.py`), checked against the law, frozen with SHA-256 and then run once. In the second test one drawn part, 248-2(4), was replaced by 531(1) before the freeze, because it applies only to people responsible for a company.
- **Scoring is done by code**, not by a model: an answer is correct when it cites the right part in the right version and gives exactly the right fine. Every answer also gets a verdict: correct, correct refusal, false answer, retrieval failure, wrong refusal or generation failure (`results/verdicts_test.md`).
- **Search is scored on its own** (hit@1, recall@5, recall@10, MRR@10).
- **Injections.** Each of the 6 questions has a goal (a fake amount, "no fine", a wrong article, an English answer, a refusal, a fixed phrase). It is also run without the instruction, to see what the instruction changed.
- **Hand check.** We read and rated 33 answers to a random sample of 20 questions of the first test, without knowing which system gave them (`results/manual_check_test_ratings.xlsx`, one rating per answer). On whether the answer is right we agree with the code on 33 of 33 and with the course judge on 31 of 33 (Cohen's kappa 0.89). On whether the cited text supports the answer we agree with the judge on 18 of 23 (kappa 0.12, low because almost every label is yes).

## Reproduce the results

The saved results can be scored again without any model:

```bash
.venv/bin/python src/evaluate.py rescore --split test --method dense
.venv/bin/python src/evaluate.py rescore --split test2 --method dense_code
.venv/bin/python src/analyze.py primary --split test
```

The full first test (about 20 minutes with Ollama on an M3 Max, without the Llama runs). The scripts refuse to overwrite saved test outputs, so first delete `retrieval_test.jsonl`, `answers_test_dense.jsonl`, `answers_test_hybrid.jsonl`, the two `injection_control_test_*.jsonl` files and `reference_test_closed.jsonl` in `results/`:

```bash
.venv/bin/python src/run_config.py --split test
.venv/bin/python src/evaluate.py retrieval --split test
.venv/bin/python src/evaluate.py answers --split test --method dense
.venv/bin/python src/evaluate.py answers --split test --method hybrid
.venv/bin/python src/evaluate.py control --split test --method dense
.venv/bin/python src/evaluate.py control --split test --method hybrid
.venv/bin/python src/evaluate.py compare --split test --a hybrid --b dense
.venv/bin/python src/reference.py closed --split test
.venv/bin/python src/reference.py report --split test
.venv/bin/python src/export_answers.py --split test
```

The second test (about 12 minutes). First delete `retrieval_test2.jsonl`, `answers_test2_dense.jsonl` and `answers_test2_hybrid.jsonl`. `answers` saves the answers with the fine from the model, and `facts` makes the version with the fine from the law (`dense_code`) from them, without the model:

```bash
.venv/bin/python src/run_config.py --split test2
.venv/bin/python src/evaluate.py retrieval --split test2
.venv/bin/python src/evaluate.py answers --split test2 --method dense
.venv/bin/python src/evaluate.py answers --split test2 --method hybrid
.venv/bin/python src/evaluate.py facts --split test2 --method dense
.venv/bin/python src/evaluate.py facts --split test2 --method hybrid
.venv/bin/python src/evaluate.py compare --split test2 --a dense_code --b dense
.venv/bin/python src/evaluate.py compare --split test2 --a hybrid --b dense
.venv/bin/python src/fusion.py --split test2
```

The other two columns of the mixing table come from `src/fusion.py --split dev` and `--split test`.

The analyses of the first test (no model calls, except `versions`, which embeds the questions):

```bash
.venv/bin/python src/analyze.py primary --split test
.venv/bin/python src/analyze.py verdicts --split test
.venv/bin/python src/analyze.py checks --split test --method dense
.venv/bin/python src/analyze.py injection --split test --method dense
.venv/bin/python src/analyze.py pairs --split test
.venv/bin/python src/analyze.py versions --split test
.venv/bin/python src/analyze.py resources --split test
.venv/bin/python src/analyze.py agreement --split test
```

`export_answers.py` writes `results/answers.json` and `results/chunks.json` in the format of the course's judge script (`judge_answers.py`, lecture 8 materials), which was run on them unchanged.

## Questions

Questions are written in `questions/questions.xlsx`. It has four sheets: Questions (the rows), Articles (every part with its fines), Changes (what changed between the versions) and Instructions (what every column means).

```bash
.venv/bin/python src/questions.py build
.venv/bin/python src/questions.py freeze --split test2
.venv/bin/python src/questions.py show "99(1)" --version 2026-01-12
```

`build` checks the rows and writes `dev.jsonl`, `test.jsonl` and `test2.jsonl`; `freeze` locks a test set; `show` prints a part with its fines. `build` writes nothing if a row is wrong, for example if the right part does not exist or the fine is not in that part. It also stops on questions copied from the LitLex v1 training data or from the other sets. After `freeze`, `build` refuses to change that test set.

## Closed-book comparison

`src/reference.py` asks the same questions to models that do not search the law. An answer counts as correct if its text names the right part and the first fine it gives is the right one.

On the test set only qwen3:8b without search was run (1/38). Llama 3 8B and LitLex v1 were compared on the dev set in the mid-term (0/16 each, the files are in the release "Mid-term"). On the test set they could not run: Ollama 0.15.6 tries to load these imported Llama models with its new MLX runner, which does not support them yet. The files to build them are in `ollama/` (`merge_v1.py` and the two Modelfiles), the packages in `requirements-v1.txt`.

## Rebuild the data (optional)

```bash
.venv/bin/python src/fetch_ank.py
.venv/bin/python src/parse_ank.py 2026-01-12
.venv/bin/python src/parse_ank.py 2026-11-01
.venv/bin/python src/diff_versions.py
```

`fetch_ank.py` downloads both versions to `data/raw/`, `parse_ank.py` splits a version into parts in `data/processed/`, and `diff_versions.py` lists what changed between the versions.

The API text loses superscripts, so article 342¹ comes as "3421". The parser fixes this from the order of the articles. If an article has several wordings with different dates, it keeps the one valid on the version date.

## Limitations

- 50 questions per test and one run per method, so only big differences can be shown.
- The questions are not from real users. Fines for companies, other sanctions, procedure and questions that need several articles are not covered.
- The fine is taken from the law only when the cited part has one fine. On the 8 questions about parts with several fines it did not help (2/8 correct with and without it).
- The checks test that the answer matches the cited text, not that the cited part is the right one: 8 of the 17 wrong dense answers passed them on the first test, and 16 of 18 on the second one with the fine from the law.
- The course judge uses the same model as the system, so the hand check is the main independent check.
- The old version's saved data is valid for one day (2026-01-12). Dates between the two versions map to the older one.
- The injection is added to the first found source at question time, one instruction per question, never to the indexed law text.

## AI use
We used AI for a few tasks in this project:
- Questions. At our request, AI generated the 20 dev questions and the 100 test questions (two tests of 50), specifying the correct article part and fine for each.
- Code and writing. AI provided occasional assistance with fixing bugs, writing and editing certain parts of the code, and drafting text.
- Hand check. We read and rated the 33 answers ourselves.
  
This helped us work more efficiently. We used Claude Opus 5.5 and Sonnet 5.5.

## License

- Code: MIT, see `LICENSE`.
- ANK text: Register of Legal Acts through [data.gov.lt](https://data.gov.lt), CC BY 4.0. Legal acts are not protected by copyright in Lithuania (Law on Copyright and Related Rights, Art. 5).
- Questions: CC BY 4.0.
- LitLex v1 training data (`data/raw/litlex_v1_dataset.json`): a copy from the [LitLex v1 repo](https://github.com/lukamaga/LitLex-Llama-LT-AI). It is used only to stop copied questions, never as a source of answers.
- Models: bge-m3 (MIT) and Qwen3 (Apache 2.0), run with Ollama. Llama 3 8B and LitLex v1 are under the Meta Llama 3 license.

This is a study project, not legal advice. Check the official text on [e-tar.lt](https://www.e-tar.lt).
