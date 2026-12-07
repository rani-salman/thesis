# Archived evaluation files

Kept as a record, not used by the current pipeline or evaluation. Moved here on 2026-12-07
during the repo clean-up; the paper correction refers to them. Current component results are in
`eval/rebuild/` (see `eval/rebuild/RESULTS.md` and `SPEC.md`).

## `simulated/` — NOT real results
These files say themselves that they are simulated or demo output. The component numbers that were
reported from them (intent 500 utterances, product matching 190/200, planner 70% on 100,
merging 98% on 200) are not backed by a real run and are replaced by the rebuilt evaluation.

| File | What it is |
|---|---|
| `text_understanding_simulated_500.json`, `text_understanding_report_20250908_223858.html` | Report says the overall analysis is "simulated for display"; the script had 10 hand-written cases. |
| `partial_match_simulated_200.json`, `partial_match_report_20250908_223358.html` | Titled "SIMULATED / DEMO"; script had 10 scenarios on 30 products. |
| `dialogue_planning_simulated_80.json`, `dialogue_planning_report_{!,2,3,4}.html` | Real runs on 20 scenarios with an older action set; the 80-case file is simulated. |
| `history_tracker_report_20250908_230436.html` | One scripted 22-turn conversation. |

## `superseded_scripts/`
The scripts that produced the files above, plus `llm_as_judge_evaluation.py` (an older judge script;
the reported judge run was made with `eval/evaluate_with_llm_judge.py`). Replaced by `eval/rebuild/`.
They import the pipeline as it was and may no longer run.

## `earlier_judge_runs/`
LLM-judge runs and conversation datasets from before the reported run. The reported run is
`eval/llm_judge_evaluation_20260104_160245.json` (25 pairs, gpt-4o), made on
`eval/evaluation_dataset_20260104_155917.json`; both stay in `eval/`.
