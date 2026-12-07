# Multi-agent seller for Arabic e-commerce negotiation

A seller chatbot built from six agents that run in a fixed order on every buyer message:

| # | Agent | Input → output | Implementation |
|---|---|---|---|
| 1 | Image Understanding Agent | buyer photo → `{Brand, Colour}` | Florence-2 + LoRA adapter (`finetune_florence2.py`), `src/image_understanding_agent.py` |
| 2 | User Intent Generator | buyer text → slots `{Brand, Colour, Price, RAM, Camera, device_type}` | LLM (`prompts/<lang>/intent_extraction.txt`), keyword backup, `src/arabic_nlp.py` |
| 3 | Persona Tracker Agent | intent + keyword slots + photo attributes → merged requirements, persona, negotiation state | `PersonaTracker` in `src/enhanced_chatbot_pipeline.py` |
| 4 | Product Matching Agent | requirements → ranked candidates labelled exact / partial / relaxed | rules, `ProductDataManager.match_products` in `src/data_manager.py` |
| 5 | Dialogue Planning Agent | state → one of six actions | LLM proposal checked against the formal action space (`src/action_space.py`) |
| 6 | Response Generation Agent | action + top-3 candidates + state → reply | LLM, one prompt per action (`prompts/<lang>/response_*.txt`) |

Every turn returns a `trace` with the state each agent produced (buyer utterance, intent, photo
attributes, merged requirements, candidates with match labels, planner proposal and final action, offer,
reply).

## Setup
```
pip install -r requirements.txt
cp .env.example .env        # set OPENAI_API_KEY
python -m pytest tests      # offline tests, no key needed
python main.py cli          # chat in the terminal;  python main.py api  for the HTTP API
```
Model: `gpt-4o-2024-08-06` for every LLM call (`config/settings.py`, `MODEL_CONFIG`). The vision adapter
is not in the repository; point `FLORENCE_ADAPTER` at it. Without it the image agent returns nothing.

## Languages
Every prompt and user-facing string is in `prompts/ar/` (the system) and `prompts/en/` (literal English
translations, for experiment E5b). `PIPELINE_LANG=en` switches the whole pipeline. The action names
inside the planner prompt stay in Arabic in both versions: they are identifiers the code parses.

## Data
`data/{phone,laptop,camera}_db_processed.json`: the product catalogue. Known catalogue quirks are listed in
`CHANGES.md`.

## Evaluation
- `eval/rebuild/`: component-level test sets (intent, product matching, persona merging, planner), their
  generators and runners (`SPEC.md`).
- `eval/e1/`: system-level experiment E1 (MAS vs single-prompt baselines A/B/C), buyer simulator, metric
  script; `RUNBOOK.md` says how to run it from the `e1-frozen` tag.
- `eval/e5/`: E5a (intent extraction, English vs Arabic).

`CHANGES.md` lists what changed since the component tests and which tests must be re-run.
