# Phase 17D offline laboratory

Read AUDIT.md first and FINDINGS.md for the decision. No application imports this package. It has no release or deployment action. Run from ai with the local data, original model, intent-312 environment and cached E5 weights. Preserve the original snapshot separately when moving machines. The ignored local directory contains private derived questions and local binaries.

```powershell
$p = "$env:LOCALAPPDATA\Fahmak\venvs\intent-312\Scripts\python.exe"
$env:HF_HUB_OFFLINE="1"
$env:OMP_NUM_THREADS="3"
& $p -m pytest -p no:cacheprovider -q
& $p -m phase17d.run
& $p -m phase17d.review
& $p -m phase17d.report
& $p -m phase17d.verify
```

Run creates a new timestamped directory. The other commands default to the newest completed comparison. Pass a fresh versioned 100-row routing CSV to run as its first argument. For review and verify pass the run directory and that same CSV, in order. Report accepts the directory. Review and replay use exclusive output creation, so run each once per directory. Only use externally adjudicated versions with separately preserved reviewer history, stable IDs and the v0.2 schema. Review status is an input assertion, not proof of authorization. Verify provenance separately. The original processor remains restricted to the original frozen cohort. New decisions appear in confirmed_only and confirmed_annotation_hits for each candidate. Provisional totals include the confirmed row.

## Reproduction and rollback

* settings.json stores seed, exploratory confidence cutoffs and model rows in order of name, feature flags (e E5, w word, c character), normalization, C, balanced weighting and lexical multiplier. Remaining defaults follow model.py and the installed scikit-learn. The baseline directly loads the frozen SVM. Validation fits one scalar temperature only. The 30 historical test rows participate only in duplicate checks.
* Snapshot local/baseline.zip contains src, models, config and requirements-classification-lock.txt. Original classifier SHA256 is 3BBCB7DC526026CFC37F3B1F5EE8E294A3AD2F2E43F7F7674BE16466E7AA5C50. E5 weights remain in the local Hugging Face cache. Preserve that cache and environment separately. No encoder revision is pinned in the original config.
* Rollback today means stopping offline scoring. Production has no experimental switch or altered path. For recovery extract the archive to an empty staging directory, compare checksums, use the original environment with its cached E5 and point the service back to the original source, config and model together. Keep the current files until a staged smoke test passes. test_rollback extracts in a temporary folder, checks byte equality and model scores. This is a local restoration test, not a service failover drill.
* No independently reviewed holdout exists. Future acceptance requires independent paired evaluation, per-class review, compound and routing gains, calibration on representative data, full regression and integration safety tests, and verified rollback. Keep promotion disabled.

## File inventory

All additions live under ai/phase17d. No pre-existing source, model or dataset edits or deletions were required. .gitignore isolates local outputs. __init__.py marks the package. AUDIT.md, README.md and FINDINGS.md record the work. audit.py validates sources and flags issues. settings.json and model.py specify normalization, features, fitting and temperature scaling. policy.py adds clauses, reference similarity and shadow decisions. metrics.py scores fixed-label confusion, calibration, selection, routing and set recovery. run.py trains, saves, reloads and scores. review.py creates prioritized review material. report.py builds comparison tables and SVG reliability plots. verify.py repeats the leading fit. test_phase17d.py adds regression cases.

Local artifacts include baseline.zip, audit/{issues.csv,sources.json}, results.xml and final-tests.xml. The incomplete 20261227-231322-216272 run stopped at review export and is excluded. Completed run 20261227-231506-282666 contains settings.json, sources.json, issues.csv, comparison.csv, comparison.md, pending.csv, one JSON, joblib and SVG per configured model, review/{sources.json,issues.csv,queue.csv} and replay/{sources.json,issues.csv,paired.json}. Use review/queue.csv and review/issues.csv for adjudication. These supersede the intermediate exports by incorporating all prior proposals, excluding routine prior approval recommendations from priority and adding lexical neighbors. No predictions or scores changed. The raw questions and reviewer metadata should remain local. Load only trusted joblib files.
