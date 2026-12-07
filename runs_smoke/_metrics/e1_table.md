| Metric | A | B | C | MAS |
|---|---|---|---|---|
| Task success: correct recommendation (TS set) |  | 100.0% [34.2, 100.0] (2/2) | 100.0% [34.2, 100.0] (2/2) | 100.0% [51.0, 100.0] (4/4) |
| Agreement reached (TS set) |  | 50.0% [9.5, 90.5] (1/2) | 50.0% [9.5, 90.5] (1/2) | 50.0% [15.0, 85.0] (2/4) |
| Hallucination per claim-bearing response (H set) |  |  |  |  |
| Hallucination per conversation (H set) |  |  |  |  |
| Redundant seller messages (TS set) |  | 0.0% [0.0, 39.0] (0/6) | 20.0% [3.6, 62.4] (1/5) | 9.1% [1.6, 37.7] (1/11) |
| Turns to agreement, mean [95% CI] (TS set) |  | 4.00 [4.00, 4.00] | 4.00 [4.00, 4.00] | 4.00 [4.00, 4.00] |
| Turns to agreement, median (TS set) |  | 4 | 4 | 4.0 |
| Latency per seller turn, s (TS set) | 1.54 [1.30, 1.90] | 2.44 [2.07, 2.93] | 3.76 [3.36, 4.17] | 3.66 [3.40, 3.93] |
| Input / output tokens per seller turn (TS set) | 291 / 65 | 832 / 117 | 85989 / 57 | 1408 / 167 |
| API cost, USD (TS set) | 0.01 | 0.02 | 0.54 | 0.06 |

Paired tests vs MAS (exact McNemar: b, c, p):
```
{
 "a_vs_mas/task_success_100": {
  "n_paired": 2,
  "task_correct_mcnemar": [
   0,
   2,
   0.5
  ],
  "halluc_conversation_mcnemar": [
   2,
   0,
   0.5
  ]
 },
 "b_vs_mas/task_success_100": {
  "n_paired": 2,
  "task_correct_mcnemar": [
   0,
   0,
   1.0
  ],
  "halluc_conversation_mcnemar": [
   0,
   0,
   1.0
  ]
 },
 "c_vs_mas/task_success_100": {
  "n_paired": 2,
  "task_correct_mcnemar": [
   0,
   0,
   1.0
  ],
  "halluc_conversation_mcnemar": [
   0,
   0,
   1.0
  ]
 }
}
```
