# E1 — single-agent baselines: setup note

Record required by the supervisor's plan ("a short note recording the snapshot string, temperature,
k, and the token count of the C context").

| Item | Value |
|---|---|
| Model snapshot (every seller, the buyer, the metric LLM steps) | `gpt-4o-2024-08-06` (`config/settings.py` `MODEL_CONFIG["openai_model"]`, `eval/e1/config.py` `MODEL`) |
| Temperature, baselines A/B/C and buyer | 0.7 |
| Temperature, MAS | unchanged per agent: intent extraction 0.7, dialogue planner 0.3, response generation 0.7, image-conflict resolver 0 |
| Metric LLM steps (claim extraction, action labels) | temperature 0, seed 7, cached in `runs/_metrics/` |
| Seeds | scenario seed `s`; buyer turn t uses `100s+2t`, seller turn `100s+2t+1` (OpenAI `seed` is best-effort) |
| k (candidates given to the Response Generation Agent and to baseline B) | 3 |
| Catalog in C | phones + laptops, 2,723 lines, one JSON object per line |
| C context, all plan fields (brand, model, colour, price, ram, p_camera, battery, released, discount) | 117,079 tokens (o200k) — over the ~80k limit |
| C context, matching fields only, whole catalog | 85,784 tokens (o200k) |
| C catalog actually used | set by `E1_C_CATALOG` (recorded in every C output as `c_catalog`); see below |
| Stopping rule | buyer accepts, buyer leaves, or 10 buyer turns |
| Code | every system runs from tag `e1-frozen`; `eval/e1/run.py` refuses otherwise and writes the tag and commit into each output |

## What was rebuilt, and why (disclose in the paper)
The plan's inputs did not exist in the repository: no task-success scenarios, no hallucination-test
conversations and no metric scripts survive (see `eval/archive/README.md`). With the author's agreement
(2026-12-07) they were rebuilt from the paper's documented design and frozen before any run:
- `sets/task_success_100.json`, `sets/hallucination_200.json` (`gen_scenarios.py`, seeds 20261207 / 20261208):
  70% phone and 15% laptop requests with ground-truth requirements and a small set of correct catalog
  products (1–30, computed by `catalog.py`, independent of the Product Matching Agent); 8% requests the
  catalog cannot satisfy (brand + budget below its cheapest phone); 7% unsupported categories.
- The buyer simulator (`buyer.py`, `prompts/buyer.txt`) is new: the old one (`eval/customer_simulator.py`)
  chose the buyer's move from the MAS's internal action and accepted by turn count, so it could not drive
  the baselines. The new buyer sees only the seller's messages and accepts only a named product that
  meets all of its requirements. Half the personas ask for a discount before buying.
- Metric code (`metrics.py`) implements the paper's rules: claim extraction + catalog check for
  hallucination; "same action twice in a row without a criteria change" for redundancy (actions labelled
  by one LLM labeller for all systems, MAS's own actions reported as a check); automatic task-success
  labels on the two E3 dimensions, to be replaced by E3's blind human labels.
- The images path is not exercised: scenarios are text-only, for all four systems.

## Changes to the MAS made before the tag (found in smoke runs)
Arabic colour/brand forms ("الأسود", "سوداء", "رمادياً") were not mapped to catalog names, so colour
never matched end to end; the response prompts had no catalog specs, so spec answers were invented;
a re-matched but identical product list was shown again; the clarifying question asked for things
already given. All fixed before tagging; component results in `eval/rebuild/RESULTS.md` predate them.

## Baseline C's catalog (decision pending with the author, 2026-12-08)
The author asked not to put the full catalog in C's context. Options built into `systems.py`:
- `scenario_brands` (default): every phone/laptop of the brands named in the 300 scenario specs, fixed before
  any system runs — 2,172 products, 68,323 tokens. Neutral: it includes the correct products and same-brand
  distractors, and does not depend on any system's output.
- `mas_mentioned`: only the products the MAS named in its own E1 conversations. This pre-filters C's catalog
  with the MAS's retrieval, so C is no longer an independent single-prompt baseline; if used, it must be
  stated in the paper as such.
- `full`: all 2,723 products, 85,784 tokens.
Whichever is used must be stated in the paper.
