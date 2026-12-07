# E5a — intent extraction, English vs Arabic (run 2026-12-07)

Same 500 intent objects, one Arabic and one English utterance each; the system's Arabic prompt and a literal
English translation (`prompts/intent_extraction_en.txt`); gpt-4o-2024-08-06, temperature 0.7; same scorer.
Results: `results/e5a.json` (every prediction), `results/e5a_table.md`.

| Slot | Arabic | English | McNemar (exact) |
|---|---|---|---|
| Brand | 500/500 | 500/500 | no discordant pairs, p = 1 |
| Colour | 500/500 | 500/500 | p = 1 |
| Price | 500/500 | 500/500 | p = 1 |
| RAM | 500/500 | 500/500 | p = 1 |
| Camera | 500/500 | 500/500 | p = 1 |

Price, every format (less than / more than / around / exact / maximum): 100/100 in both languages.
Arabic price errors to categorise: none. Rule-based fallbacks: 0 in both languages.

## What follows, per the plan
- Arabic price accuracy is not worse than English, so the CAMeL Tools normalisation step is **not** added.
- Report the paired table; state that no price errors are specific to Arabic; remove the sentences in the
  introduction and §5 that attribute extraction difficulty to Arabic morphology.
- The paper's "Price 80%" came from a report that labels itself simulated (see `eval/archive/README.md`);
  the rebuilt run before the prompt fix scored 26/50 on price on the dev sample, all from the prompt dropping
  the bound word, which the fix addressed (`eval/rebuild/RESULTS.md`).

## Caveat to raise with the supervisor
Both sets are clean single sentences with one of five fixed price formats, so both languages are at ceiling
and the comparison cannot show a difference. The plan's error categories (Arabic-Indic numerals, number-word
agreement, range phrasing, currency handling) do not occur in this set by design. A harder paired set that
includes them would be a new experiment design, so it is left for the supervisor to decide.
