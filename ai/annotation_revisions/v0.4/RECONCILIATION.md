# Routing evaluation v0.4 — reconciliation

The 99 decisions in Fahmak_Phase17F_reviewed_final_v3.xlsx (Human Review) and its CSV match in all 14 fields, including order and Arabic text. The workbook reference matches all 20 official intents. Each review ID appears once in both exports, blind.csv and pending.csv. The IDs are B-001 through B-100 except B-060. All source texts match v0.3 exactly. B-060 carries forward separately from the v0.3 human decision. No additional label approval was inferred.

| Source | Count | v0.4 handling |
|---|---:|---|
| [Approved](approved.csv) | 66 | Human intent labels in textual order, approved |
| [Ambiguous](ambiguous.csv) | 17 | No target or probable intent, needs_revision, clarification |
| [ASR pending](asr_pending.csv) | 16 | Only probable_intents populated for analysis, needs_revision, clarification |
| Prior human decision | 1 | B-060 remains human_confirmed, OTHER, unsupported |
| Total | 100 | 67 resolved and 33 unresolved |

The reviewed files record team_reviewer_01 on 2026-12-28. The original notes disclose AI assistance in rationale drafting. Reviewer identity and independence cannot be authenticated from the files alone. Review provenance, source rationale, uncertainty, transcript status and notes are retained. The inherited rationale text on B-036 and B-037 reflects earlier interpretations. Their v3 uncertainty fields and empty labels control. Do not extract labels from rationale text.

## Differences from v0.3

- The 99 pending statuses become 66 approved and 33 needs_revision. B-060 keeps the prior chat decision and date. All source metadata, question texts, group IDs, categories, routes and ASR certainty fields are unchanged.
- B-030 now lists EMOTIONAL_STATE then SLEEP_REQUEST. The set is unchanged. The other 16 compound pairs retain textual order. B-018, B-021, B-029 and B-082 match the explicit confirmations. B-074 retains the original question.
- B-035 through B-051 lack a sufficient referent. B-085 through B-100 retain the v0.3 probable labels separately from expected_intents. The simulated ASR texts have no independently verified audio. All 33 retain clarification. No other expected intent set changed.
- FA-NEW-0138 stayed OTHER in both expansion files. No evaluation ID occurs in the training split manifest. The existing exact and character similarity screen returned no normalized or near matches. This does not prove independence of paraphrases.

## Validation evidence

[Summary and file fingerprints](summary.json) records counts, overlap results and SHA-256 checksums of the inputs and exports. Dataset and three subset files passed readback. The combined checksum of 198 pre-existing data, report, configuration, model, phase, v0.3 and source files was identical before and after generation (2617277d0ca8073a994a585afa88d5b744a0080bbc4b6f3e9875b8122461f2a1). Existing development work was left in place. The new reconciliation script refuses to overwrite the dataset or revision directory.
