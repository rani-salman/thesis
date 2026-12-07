# Changes in the initial (e1-frozen) code, and which component results still hold

The component tests (`eval/rebuild/`) ran on the earlier code. This version reviewed the whole pipeline
before system-level testing. An agent whose code and prompts did not change keeps its component result;
an agent that changed is re-tested on this code.

## Component results
| Agent | Changed? | Component result |
|---|---|---|
| User Intent Generator | LLM prompt and call unchanged (prompt moved to `prompts/ar/intent_extraction.txt`, byte-identical). The keyword backup was rewritten (whole-word matching), but the held-out run used it 0 times | **stands** (held-out 450/450); E5a stands (English prompt byte-identical) |
| Product Matching Agent | `get_ranked_matches` unchanged (English camera words added; the test queries have none). New wrapper `match_products` used by the pipeline: labels, brand canonicalisation | **stands** (held-out set C, Recall@10 169/200) |
| Persona Tracker (merging) | keyword slots it falls back on now match whole words ("فضي" no longer matches inside "تفضيل", "ابل" inside "قابل"); a camera question without a value is not a requirement; resolver prompt names the device type | **re-run** |
| Dialogue Planning Agent | prompt names the device type instead of always "phones"; a price objection or discount request after an offer now gets the counter-offer (before, the LLM's "make another offer" was kept); discount words count as an objection | **re-run** |
| Image Understanding Agent | the pipeline now loads the fine-tuned Florence-2 LoRA adapter (before, it loaded the base model with a caption heuristic and was never called) | stands for the same adapter (accuracy comes from the fine-tuning evaluation) |
| Response Generation Agent | not tested in isolation | — |

## Pipeline changes
- Prompts and strings in files, Arabic and literal English (`prompts/`, `PIPELINE_LANG`), for E5b.
- Product matching in the pipeline used two different matchers (a filter for exact matches in catalogue
  order, the ranker otherwise; the filter ignored the camera). Now one: `match_products`, ranked, with
  each candidate labelled exact / partial (unmet only because the catalogue field is null) / relaxed.
- A model named as the brand ("huawei honor 8") is matched on its brand instead of finding nothing.
- Requirements are compared by meaning ("أسوس" = "Asus"), so rewording does not reset the offer.
- Counter-offers use the catalogue: the laptop's own discounted price, else the cheapest presented product
  below the current price, else the seller says the price is final. Offer prices are carried to deal
  closure. Every offer prompt forbids invented discounts.
- Clarifying questions ask only for requirements the matcher can use for that device (laptops: price, brand).
- Opening requests for TVs, printers, consoles ... are recognised as unsupported (keyword table, first turn).
- Alef spelling variants of brands ("آسوس", "آيسر") and missing brand spellings ("زتي إي") are mapped.
- English keywords for acceptance and objection (E5b).
- Per-turn `trace` in every response (E4 logging hook).
- Planner fallback without an LLM uses the formal action space (the old rule fallback returned actions
  outside it, including ending the conversation on a purchase).
- Removed dead code: unused utterance generator, legacy planners and templates, unused prompt templates.

## Evaluation inputs
- Hallucination test = the 100 task-success conversations + 100 extra (`eval/e1/sets/hallucination_extra_100.json`).
- Buyer simulator: told that its listed requirements are its only ones (it was inventing screen size and storage).

## Known catalogue quirks (data left as released)
- About 40 phone rows have concatenated RAM values (12, 23, 34, 46, 234 ...) and 3 have text in the RAM field.
- The phone catalogue includes some tablets (e.g. Galaxy Tab, MediaPad).
- Laptops have no colour, RAM or camera fields; only laptops have a `discount` (discounted price) field.
