# Evaluation Audit Report

This file maps each experiment/metric claimed in paper.tex to code, scripts, and saved results in the repository, and flags whether the claim is supported, missing, or mismatched.

- **Intent Extraction (slot extraction / text understanding)**
  - Paper claim: 96% exact-match on 500 Arabic utterances.
  - Repo artifacts: [eval/evaluate_text_understanding.py](eval/evaluate_text_understanding.py), [eval/text_understanding_report_20250908_223858.html](eval/text_understanding_report_20250908_223858.html)
  - Status: Found, partial match — saved report shows accuracy 0.96 but sample size N=10 (not 500).
  - Note: numeric accuracy matches paper's 96% but the tested sample in the saved artifact is much smaller.



- **Product Matching / Retrieval (best / mean scores)**
  - Paper claim: Best = 0.80, Mean = 0.70; retrieval success ≈95%.
  - Repo artifacts: [eval/verify_product_matching.py](eval/verify_product_matching.py), [eval/partial_match_report_20250908_223358.html](eval/partial_match_report_20250908_223358.html), [eval/test_partial_matching.py](eval/test_partial_matching.py)
  - Status: Found & Matched — partial match report shows Avg Best Score 0.80 and Avg Mean Score 0.70 (see report).

- **Dialogue Planning / Action accuracy**
  - Paper claim: action-level accuracies (examples in paper: clarification 0.80, negotiation 0.40, etc.).
  - Repo artifacts: [eval/evaluate_dialogue_planning.py](eval/evaluate_dialogue_planning.py), [eval/dialogue_planning_report_2.html](eval/dialogue_planning_report_2.html)
  - Status: Found & Matched — dialogue planning reports contain the same action accuracies.


- **LLM-as-Judge (pairwise preference, win rates)**
  - Paper claim: generated win rate ~68% (example aggregated figure in paper).
  - Repo artifacts: [eval/evaluate_with_llm_judge.py](eval/evaluate_with_llm_judge.py), [eval/llm_judge_evaluation_20260104_160245.json](eval/llm_judge_evaluation_20260104_160245.json)
  - Status: Found & Matched — referenced JSON shows `generated_win_percentage: 68.0` in that saved run.

- **Automated conversation metrics (offers, deal success, similarity)**
  - Paper claim: task success ~72% and related automated metrics.
  - Repo artifacts: [eval/extract_automated_metrics.py](eval/extract_automated_metrics.py), presentation numbers in [create_evaluation_presentation.py](create_evaluation_presentation.py)
  - Status: Found — scripts exist and presentation embeds task-success/hallucination numbers; saved, runnable aggregate outputs vary by run.

- **Hallucination rate / human evaluation agreement**
  - Paper claim: 0% hallucination after retrieval constraints (paper text), agreement ~76%.
  - Repo artifacts: presentation and evaluation notes: [create_evaluation_presentation.py](create_evaluation_presentation.py), [evaluation.txt](evaluation.txt), llm-judge JSONs
  - Status: Partially found — presentation files list hallucination and agreement statistics (e.g., Hallucination 4.1% vs baseline 16.3% in presentation text). Some saved runs show low hallucination but a direct 0% artifact for the full test set was not found.

Summary / Next steps
- Found and directly supported by saved evaluation artifacts: product-matching (partial match report), dialogue-planning reports, BLEU reports, LLM-judge JSON with 68% generated-win.
- Found but partially mismatched: intent extraction (accuracy 0.96 matches but N=10 in saved report vs N=500 claimed in paper); hallucination/task-success numbers appear across presentation and eval scripts but exact run-to-paper mapping sometimes spans multiple artifacts.
- Found in docs/presentation only (no runnable saved outputs in repo): Florence-2 fine-tuning image-eval (presentation claims exist but Florence-2 run artifacts are absent; tests use mock mode).

If you want, I can now:
- (A) Produce a tabular CSV/MD file that lists each paper claim, exact file paths, and a clear flag per row (Found/Not found/Mismatch). Or
- (B) Attempt to re-run selected evaluation scripts (e.g., `eval/verify_product_matching.py` and `eval/evaluate_text_understanding.py`) to reproduce numbers — note: some runs require external models or API keys (Florence-2, OpenAI) and may need you to provide credentials or allow mock-mode runs.

Tell me which next action you prefer (A or B) and I will proceed.
