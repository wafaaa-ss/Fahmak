# Annotation readiness and provenance

The v0.1 and v0.2 records, Phase 17C history and Phase 17E review contain each ID B-001 through B-100 once. The Phase 17D queue contains exactly those IDs minus B-060. audit.py checked texts, status, source fields, original and applied targets, IDs, group metadata in prior queue exports and the numeric mapping of all 20 intent names. It found one recorded human chat correction and 99 pending AI-assisted reviews. No decision was made here. This establishes consistency of the supplied files, not authentication of reviewers.

Use local/blind.csv first. Record the intended question, number of independently answerable requests and labels without seeing model scores. Keep decisions in a separate version with ID, original text, reviewer, date, rationale and uncertainty. Then reconcile against local/pending.csv. The confidence column describes the experimental classifier only. A prior recommendation of approved has no authority to close an item.

| Priority | Count | Reason |
|---|---:|---|
| 1 | 16 | Prediction disagreement, incomplete compound set or unapplied correction/discussion |
| 2 | 42 | Ambiguity, narrow gap, family or scope boundary after excluding priority 1 |
| 3 | 41 | Remaining pending rows still require human review |

First pass covers B-004, B-018, B-025, B-028, B-030, B-034, B-055, B-056, B-061, B-066, B-067, B-068, B-074, B-082, B-093 and B-096. All 17 ambiguous rows carry an explicit ambiguity flag. Determine whether a missing referent prevents a single label. Review B-030 ordering separately from unordered set correctness. Keep B-074 wording unchanged unless a reviewer creates a new version. For B-067 distinguish printing a receipt from contacting relatives. Assess unsupported topics independently of their resemblance to familiar requests.

## Definition decision required

B-060 is already confirmed GENERAL_NEEDS. Preserve it. Ask the intent owner to decide the general scope of concrete device assistance and whether the open-ended definition needs revision. Compare FA-NEW-0138 and the other 23 relabel records against original reviewer evidence before any further training. Phase 17D described these as outstanding proposals. In fact all 24 current raw and processed labels match the audit's proposed values and differ from its original values. The current raw CSV is not a pre-change snapshot for those rows. The audit alone cannot establish authorization or timing. No values were reverted or approved.

The fresh probes are separate synthetic diagnostics. They do not join the 99-row human queue. Future independent validation needs new, blinded human examples and an adjudicated taxonomy. No integration decision or other team's code is needed for this offline report.
