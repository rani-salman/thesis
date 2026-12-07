# E1 runbook

1. Commit everything, then freeze the code:
   `git tag -a e1-frozen -m "Code state for E1 runs" && git push origin e1-frozen`
   Record `git rev-parse e1-frozen` in `runs/run_log.md` (run.py also writes it into every output).
2. Run each system on both sets (resumable; skips files that exist):
   ```
   export OPENAI_API_KEY=...
   for s in a b c mas; do
     python -m eval.e1.run $s task_success_100
     python -m eval.e1.run $s hallucination_extra_100
   done
   ```
   Outputs: `runs/{a,b,c,mas}/{scenario_id}.json`, one per conversation, with every prompt sent and reply
   received, per-turn latency and tokens, the tag and the commit.
3. Metrics, same script for all systems: `python -m eval.e1.metrics` → `runs/_metrics/e1_table.md`,
   `e1_metrics.json` (Wilson 95% CIs on rates, bootstrap CIs on means, exact McNemar vs MAS).
4. If a real bug is found mid-run: fix, make a new tag (`e1-frozen-2`, set `E1_TAG`), delete `runs/`
   outputs and rerun every system on both sets.

Smoke tests (`--allow-untagged`) go to `runs_smoke/` and are not results.
