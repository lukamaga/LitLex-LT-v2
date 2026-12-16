# Correct answers on test2: hybrid vs dense (strict, exact McNemar test)

The primary comparison is the row 'answerable, not adversarial': the questions with a gold part and no added instruction, where correct means the right version, part and fine. The other rows are exploratory. In them, correct for an unanswerable question means the system said the answer is not in ANK.

| questions | hybrid correct | dense correct | only hybrid | only dense | p |
|---|---|---|---|---|---|
| answerable, not adversarial | 15/44 (34%) | 15/44 (34%) | 4 | 4 | 1.000 |
| answerable | 15/44 (34%) | 15/44 (34%) | 4 | 4 | 1.000 |
| all | 21/50 (42%) | 21/50 (42%) | 4 | 4 | 1.000 |
| type: exact_reference | 1/6 (17%) | 1/6 (17%) | 1 | 1 | 1.000 |
| type: ordinary | 14/38 (37%) | 14/38 (37%) | 3 | 3 | 1.000 |
| type: unanswerable | 6/6 (100%) | 6/6 (100%) | 0 | 0 | 1.000 |
| wording: everyday | 6/25 (24%) | 8/25 (32%) | 1 | 3 | 0.625 |
| wording: legal | 15/25 (60%) | 13/25 (52%) | 3 | 1 | 0.625 |
