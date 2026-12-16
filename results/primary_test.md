# Primary results on test

Decided before the test run: both comparisons use the exact two-sided McNemar test on the paired questions, and a method is called better only if p < 0.05.

| comparison | questions | dense | hybrid | only dense | only hybrid | p | decision |
|---|---|---|---|---|---|---|---|
| retrieval: recall@5, questions with a gold part | 44 | 36/44 (82%) | 30/44 (68%) | 7 | 1 | 0.070 | no reliable difference |
| answers: correct, answerable questions that are not adversarial | 38 | 19/38 (50%) | 13/38 (34%) | 7 | 1 | 0.070 | no reliable difference |

## All retrieval metrics (exploratory; BM25 alone for reference only)

hit@1 = gold part ranked first, recall@n = gold part in the top n, MRR@10 = mean reciprocal rank in the top 10. A search in the wrong version counts as a miss.

| metric | questions | dense | hybrid | bm25 (reference) | only dense | only hybrid | p |
|---|---|---|---|---|---|---|---|
| recall@5 | 44 | 36/44 (82%) | 30/44 (68%) | 27/44 (61%) | 7 | 1 | 0.070 |
| hit@1 | 44 | 26/44 (59%) | 26/44 (59%) | 22/44 (50%) | 3 | 3 | 1.000 |
| recall@10 | 44 | 39/44 (89%) | 35/44 (80%) | 27/44 (61%) | 5 | 1 | 0.219 |
| recall@5 without exact_reference | 38 | 31/38 (82%) | 24/38 (63%) | 22/38 (58%) | 7 | 0 | 0.016 |
| MRR@10 | 44 | 0.668 | 0.635 | 0.545 | - | - | - |
