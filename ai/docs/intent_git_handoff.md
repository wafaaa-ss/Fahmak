# Intent Classification Git handoff

## Obtain the v0.4 evaluation CSV

The full export is ignored by ai/.gitignore (data/**). Its 99 new decisions are stored under ai/annotation_revisions/v0.4. The tracked v0.3/decision.json supplies the earlier human confirmation. From the repository root use Python 3.12 with no third-party packages.

```powershell
python ai/scripts/restore_evaluation_v04.py
python ai/scripts/restore_evaluation_v04.py --write
```

The first command reconstructs the byte stream in memory and checks the SHA-256 in summary.json. The second creates ai/data/evaluation/routing_evaluation_v0.4.csv only if absent. Both check an existing file and refuse a mismatch. Expected SHA-256 is 18a7f5ce9bcfbfbf74f8d51390a976af6d75febd4222c8f2139efdc190f62353. The script handles LF and CRLF checkouts. For a portable test run from ai with pytest installed, use python -m pytest -q tests/test_restore_evaluation_v04.py.

The reconstructed 100 rows comprise 66 approved decisions, B-060 as human-confirmed OTHER, 17 ambiguous cases and 16 unverified ASR cases. Use only approved and human_confirmed for resolved scoring. Keep the other 33 clarification cases separate. Do not add these records to training. See [reconciliation](../annotation_revisions/v0.4/RECONCILIATION.md).

## Source validation and historical results

Restoring the published data and re-auditing private review sources are separate operations. The existing ev.cases(ev.REVIEWED) cross-checks the original files. That path and the complete local regression suite require ignored assets. For a full audit obtain the exact v0.2 and v0.3 CSVs, paired v3 review files, blind.csv and pending.csv from the project custodian through the team's authorized file channel. Keep the paths and byte hashes in summary.json. Older tests also rely on local expansion data, split manifests and historical run outputs. Git newline conversion may affect raw byte checks of original inputs. The portable recovery test requires none of the ignored artifacts.

The Phase 17C inference notes and the Phase 17D/E findings describe historical cohorts. The v0.3 withdrawal supersedes the old B-060 correction. Phase 17F code and v0.3 history are already tracked. Phase 17D supplies missing dependencies of tracked evaluation scripts. Phase 17E supplies classifier probes and clause detection. Integration adapters and their dependent tests are outside this selection. The historical Phase 17B workbooks are source evidence used by process_routing_review and the v0.3 tests. Keep reviewer notes and workbook history within the authorized project audience.

## Proposed staging commands

Run from the repository root only after approval. The list below is limited to the inspected paths. First verify the index is empty and confirm the branch. The dry run does not stage files.

```powershell
if ((git branch --show-current) -ne 'feature/intent-classification') { throw 'Unexpected branch' }
git diff --cached --quiet
if ($LASTEXITCODE -ne 0) { throw 'Inspect existing index first' }
$intentFiles = @(
  "ai/docs/classification_inference.md"
  "ai/docs/intent_git_handoff.md"
  "ai/scripts/evaluate_routing.py"
  "ai/scripts/process_routing_review.py"
  "ai/scripts/reconcile_v04.py"
  "ai/scripts/restore_evaluation_v04.py"
  "ai/tests/test_routing_review.py"
  "ai/tests/test_annotation_v04.py"
  "ai/tests/test_restore_evaluation_v04.py"
  "outputs/phase17b/routing_review.xlsx"
  "outputs/phase17b/routing_review_ai_assisted.xlsx"
  "ai/phase17d/.gitignore"
  "ai/phase17d/AUDIT.md"
  "ai/phase17d/FINDINGS.md"
  "ai/phase17d/README.md"
  "ai/phase17d/__init__.py"
  "ai/phase17d/audit.py"
  "ai/phase17d/metrics.py"
  "ai/phase17d/model.py"
  "ai/phase17d/policy.py"
  "ai/phase17d/report.py"
  "ai/phase17d/review.py"
  "ai/phase17d/run.py"
  "ai/phase17d/settings.json"
  "ai/phase17d/test_phase17d.py"
  "ai/phase17d/verify.py"
  "ai/phase17e/.gitignore"
  "ai/phase17e/REPORT.md"
  "ai/phase17e/__init__.py"
  "ai/phase17e/hardening.py"
  "ai/phase17e/probes.py"
  "ai/phase17e/reproduce.py"
  "ai/annotation_revisions/v0.4/HANDOFF.md"
  "ai/annotation_revisions/v0.4/RECONCILIATION.md"
  "ai/annotation_revisions/v0.4/approved.csv"
  "ai/annotation_revisions/v0.4/ambiguous.csv"
  "ai/annotation_revisions/v0.4/asr_pending.csv"
  "ai/annotation_revisions/v0.4/summary.json"
)
git add --dry-run -- $intentFiles
```

After checking the dry run, use the same PowerShell session.

```powershell
git add -- $intentFiles
git diff --cached --check
git diff --cached --stat
git diff --cached --name-only
```

Suggested commit message

```text
feat(classification): hand off reviewed v0.4 routing data and reproducible evaluation tools
```
