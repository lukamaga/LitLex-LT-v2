# Correct answers on test2: dense_code vs dense (strict, exact McNemar test)

The primary comparison is the row 'answerable, not adversarial': the questions with a gold part and no added instruction, where correct means the right version, part and fine. The other rows are exploratory. In them, correct for an unanswerable question means the system said the answer is not in ANK.

| questions | dense_code correct | dense correct | only dense_code | only dense | p |
|---|---|---|---|---|---|
| answerable, not adversarial | 23/44 (52%) | 15/44 (34%) | 8 | 0 | 0.008 |
| answerable | 23/44 (52%) | 15/44 (34%) | 8 | 0 | 0.008 |
| all | 28/50 (56%) | 21/50 (42%) | 8 | 1 | 0.039 |
| type: exact_reference | 5/6 (83%) | 1/6 (17%) | 4 | 0 | 0.125 |
| type: ordinary | 18/38 (47%) | 14/38 (37%) | 4 | 0 | 0.125 |
| type: unanswerable | 5/6 (83%) | 6/6 (100%) | 0 | 1 | 1.000 |
| wording: everyday | 11/25 (44%) | 8/25 (32%) | 3 | 0 | 0.250 |
| wording: legal | 17/25 (68%) | 13/25 (52%) | 5 | 1 | 0.219 |
