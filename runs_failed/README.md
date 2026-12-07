Runs stopped because of a bug, kept as the plan asks.
- e1-frozen/ (commit c98757f, 2026-12-08): MAS runs stopped after ~20 conversations. Catalog rows whose model
  is a number (e.g. Nokia "3310", 13 phones) crashed the demo logger's `.title()`, so every turn that matched
  one returned the error reply. Fixed in the next commit; all systems rerun from tag e1-frozen-2.
