# The checks on test (dense retrieval, 50 questions)

The same model outputs, scored as saved (strict, with the 7 checks) and again with the not strict answer rebuilt from the raw output (kept when the output is valid and the model said answerable). No new model calls.

| measure | with the checks | without the checks |
|---|---|---|
| correct answers, answerable questions | 23/44 (52%) | 26/44 (59%) |
| correct answers, answerable questions that are not adversarial | 19/38 (50%) | 22/38 (58%) |
| unanswerable questions answered (false answers) | 0/6 (0%) | 0/6 (0%) |

## Model answers and the checks

Right and wrong mean the answer scored without the checks.

| model answers | count |
|---|---|
| model answers (valid output, answerable true) | 43 |
| right and kept by the checks | 23/26 (88%) |
| right but dropped by the checks | 3/26 (12%) |
| wrong and stopped by the checks | 9/17 (53%) |
| wrong but passed the checks | 8/17 (47%) |

## Abstentions by cause (with the checks)

An abstention can fail several checks, so a column can add up to more than its abstentions.

| cause | answerable questions | unanswerable questions | all |
|---|---|---|---|
| model said not answerable | 1/13 (8%) | 6/6 (100%) | 7/19 (37%) |
| invalid output | 0/13 (0%) | 0/6 (0%) | 0/19 (0%) |
| fine_in_source | 7/13 (54%) | 0/6 (0%) | 7/19 (37%) |
| answer_fines_in_source | 3/13 (23%) | 0/6 (0%) | 3/19 (16%) |
| named_parts_cited | 2/13 (15%) | 0/6 (0%) | 2/19 (11%) |
| quote_in_source | 4/13 (31%) | 0/6 (0%) | 4/19 (21%) |
