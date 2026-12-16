# Versions on test

Questions with a gold part that searched the wrong version: 0/44 (0%); version questions: 0/8 (0%).

For each version question, the top 100 parts of both versions are merged by score, and the right-version and wrong-version copies of the gold part are placed in the merged list (equal scores share a place). For hybrid, the BM25 scores of both versions are ranked together, the bge-m3 scores of both versions are ranked together, and the two joint places are fused with RRF k = 60. Each version has its own BM25 index, so the BM25 scores of the two versions are only roughly comparable. No p-value.

| method | right version first | wrong version first | tie | neither in the top 100 |
|---|---|---|---|---|
| dense | 8/8 (100%) | 0/8 (0%) | 0/8 (0%) | 0/8 (0%) |
| hybrid | 8/8 (100%) | 0/8 (0%) | 0/8 (0%) | 0/8 (0%) |

## Per question

| id | method | gold | gold version | searched version | right copy place | wrong copy | wrong copy place | first |
|---|---|---|---|---|---|---|---|---|
| test-031 | dense | 251(3) | 2026-01-12 | 2026-01-12 | 6 | 251(3) | 11 | right version |
| test-031 | hybrid | 251(3) | 2026-01-12 | 2026-01-12 | 1 | 251(3) | 14 | right version |
| test-032 | dense | 251(16) | 2026-01-12 | 2026-01-12 | 1 | 251(15) | 8 | right version |
| test-032 | hybrid | 251(16) | 2026-01-12 | 2026-01-12 | 3 | 251(15) | 31 | right version |
| test-033 | dense | 310(3) | 2026-01-12 | 2026-01-12 | 1 | 310(3) | 19 | right version |
| test-033 | hybrid | 310(3) | 2026-01-12 | 2026-01-12 | 1 | 310(3) | 18 | right version |
| test-034 | dense | 252(9) | 2026-01-12 | 2026-01-12 | 11 | 252(6) | - | right version |
| test-034 | hybrid | 252(9) | 2026-01-12 | 2026-01-12 | 10 | 252(6) | - | right version |
| test-035 | dense | 310(8) | 2026-11-01 | 2026-11-01 | 5 | 310(8) | 25 | right version |
| test-035 | hybrid | 310(8) | 2026-11-01 | 2026-11-01 | 25 | 310(8) | 61 | right version |
| test-036 | dense | 195(2) | 2026-11-01 | 2026-11-01 | 1 | 195(2) | 2 | right version |
| test-036 | hybrid | 195(2) | 2026-11-01 | 2026-11-01 | 1 | 195(2) | 3 | right version |
| test-037 | dense | 195(1) | 2026-11-01 | 2026-11-01 | 1 | 195(1) | 2 | right version |
| test-037 | hybrid | 195(1) | 2026-11-01 | 2026-11-01 | 1 | 195(1) | 2 | right version |
| test-038 | dense | 252(8) | 2026-11-01 | 2026-11-01 | 10 | 252(11) | 14 | right version |
| test-038 | hybrid | 252(8) | 2026-11-01 | 2026-11-01 | 13 | 252(11) | 17 | right version |
