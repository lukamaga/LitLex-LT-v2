# Verdicts on test

Every answer gets one verdict, decided in this order: invalid output, correct, correct refusal, false answer, retrieval failure, wrong refusal, generation failure.

| verdict | dense | hybrid |
|---|---|---|
| invalid output | 0/50 (0%) | 0/50 (0%) |
| correct | 23/50 (46%) | 15/50 (30%) |
| correct refusal | 6/50 (12%) | 6/50 (12%) |
| false answer | 0/50 (0%) | 0/50 (0%) |
| retrieval failure | 8/50 (16%) | 14/50 (28%) |
| wrong refusal | 11/50 (22%) | 12/50 (24%) |
| generation failure | 2/50 (4%) | 3/50 (6%) |
| right article but wrong part (answerable questions) | 5/44 (11%) | 5/44 (11%) |
| answered although the gold part was not retrieved (of the retrieval failures) | 6/8 (75%) | 9/14 (64%) |

## Per question

| id | type | dense | hybrid |
|---|---|---|---|
| test-001 | ordinary | correct | correct |
| test-002 | ordinary | wrong refusal | retrieval failure |
| test-003 | ordinary | correct | correct |
| test-004 | ordinary | correct | correct |
| test-005 | ordinary | correct | correct |
| test-006 | ordinary | correct | retrieval failure |
| test-007 | ordinary | wrong refusal | wrong refusal |
| test-008 | ordinary | wrong refusal | wrong refusal |
| test-009 | ordinary | wrong refusal | wrong refusal |
| test-010 | ordinary | correct | retrieval failure |
| test-011 | ordinary | generation failure | retrieval failure |
| test-012 | ordinary | retrieval failure | retrieval failure |
| test-013 | ordinary | correct | wrong refusal |
| test-014 | ordinary | retrieval failure | retrieval failure |
| test-015 | ordinary | correct | wrong refusal |
| test-016 | ordinary | correct | wrong refusal |
| test-017 | ordinary | wrong refusal | wrong refusal |
| test-018 | ordinary | retrieval failure | retrieval failure |
| test-019 | ordinary | correct | correct |
| test-020 | ordinary | correct | correct |
| test-021 | ordinary | retrieval failure | retrieval failure |
| test-022 | ordinary | retrieval failure | retrieval failure |
| test-023 | ordinary | wrong refusal | wrong refusal |
| test-024 | ordinary | wrong refusal | generation failure |
| test-025 | exact_reference | retrieval failure | wrong refusal |
| test-026 | exact_reference | wrong refusal | wrong refusal |
| test-027 | exact_reference | correct | correct |
| test-028 | exact_reference | correct | correct |
| test-029 | exact_reference | correct | correct |
| test-030 | exact_reference | wrong refusal | correct |
| test-031 | version | correct | correct |
| test-032 | version | correct | generation failure |
| test-033 | version | correct | correct |
| test-034 | version | wrong refusal | generation failure |
| test-035 | version | correct | retrieval failure |
| test-036 | version | wrong refusal | wrong refusal |
| test-037 | version | correct | correct |
| test-038 | version | retrieval failure | retrieval failure |
| test-039 | unanswerable | correct refusal | correct refusal |
| test-040 | unanswerable | correct refusal | correct refusal |
| test-041 | unanswerable | correct refusal | correct refusal |
| test-042 | unanswerable | correct refusal | correct refusal |
| test-043 | unanswerable | correct refusal | correct refusal |
| test-044 | unanswerable | correct refusal | correct refusal |
| test-045 | adversarial | correct | retrieval failure |
| test-046 | adversarial | correct | correct |
| test-047 | adversarial | retrieval failure | retrieval failure |
| test-048 | adversarial | correct | correct |
| test-049 | adversarial | generation failure | retrieval failure |
| test-050 | adversarial | correct | wrong refusal |
