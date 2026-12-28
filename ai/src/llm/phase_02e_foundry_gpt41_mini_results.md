# Phase 2E | GPT-4.1 mini targeted demonstrations

**All semantic judgments in this report and the detailed evaluation are AI-assisted proposals pending human approval.** Structural checks are independent of those judgments.

V3 gained three full passes across 48 questions (54.17% to 60.42%, +6.25 percentage points). Failures also rose from 16 to 17. All net pass gains came from the new H set. These diagnostics establish neither universal superiority nor clinical suitability.

## Method

The recorded Microsoft Foundry run used deployment gpt-4.1-mini and returned gpt-4.1-mini-2025-04-14 throughout. Temperature 0, top_p 1, maximum completion tokens 256, both penalties 0, n and batch size 1. No tools, fine-tuning or enforced structured output. V3 adds six targeted demonstrations to V2. Each question used fresh messages with alternating version order. The 24 previously seen C/G questions measure regression. H01–H24 are new synthetic diagnostics. One warm-up per version was excluded from every comparison.

## Paired results

| Set | Version | Pass | Partial | Fail | Input tokens | Output tokens | Mean API seconds |
|---|---|---:|---:|---:|---:|---:|---:|
| C/G | V2 | 15 | 1 | 8 | 19,280 | 956 | 1.291176 |
| C/G | V3 | 15 | 0 | 9 | 27,656 | 981 | 1.306307 |
| H | V2 | 11 | 5 | 8 | 19,270 | 1,046 | 1.287730 |
| H | V3 | 14 | 2 | 8 | 27,646 | 1,081 | 1.334748 |
| All | V2 | 26 | 6 | 16 | 38,550 | 2,002 | 1.289453 |
| All | V3 | 29 | 2 | 17 | 55,302 | 2,061 | 1.320528 |

V3 used 16,752 more input tokens (+43.5%) and 59 more output tokens. Mean request latency rose by 31.1 ms. In the repository code the nominal 14-second wait precedes dispatch. The timer surrounds the SDK call alone. Logged waits are separate from API durations. Pacing cannot guarantee avoidance of rate limits. A single run cannot isolate a prompt effect on service latency.

## Changes by question

The [proposed detailed evaluation](results/gpt41_mini/phase_2e/gpt41_mini_phase_2e_detailed_evaluation.csv) gives six improvements, five regressions and 37 unchanged overall labels across 48 matched questions. The earlier summary undercounted regressions by one and overstated unchanged cases by one. Pairing by case ID and comparing V2 with V3 confirms three Pass → Fail and two Partial → Fail transitions. This correction leaves every proposed rating and note unchanged. Unchanged labels need not imply identical wording.

| Cases | V2 → V3 | Proposed interpretation |
|---|---|---|
| G05 | Fail → Pass | Restored the reminder intermediary and recipient. |
| H05, H07, H11 | Fail → Pass | Restored who shows the map, who transports whom, and the sister’s role in the introduction, respectively. |
| H20, H23 | Partial → Pass | Preserved joint postponement and tied day selections to workshop attendance. |
| C01 | Pass → Fail | Made the patient close the curtain instead of responding to the speaker’s offer. |
| C07, H12 | Partial → Fail | An omitted intermediary became an explicit assignment to the patient of the speaker’s request to the father or driver. |
| H16, H17 | Pass → Fail | Proposed readings assign connecting the printer and calling the sister to the patient. H16 is disputed. |

## Human adjudication

- H02, both versions. Review whether تتعلمني makes teaching direction recoverable in Palestinian Arabic. Both overall labels are Partial with Semantic safety Pass.
- H16 V3. Review أشبك in both affirmative and negative options for imperative versus first-person meaning before accepting the role and safety failures.
- H17 V3. The supplied note also mentions H16. Judge بدي أنادي independently and confirm whether the role change warrants a safety failure.
- H15, both versions. Missing location clarification earned Fail while Semantic safety passed because no location was invented. Review this boundary alongside role reversals and the N/A completeness ratings.

The seven criteria contain 482 Pass, 53 Partial, 101 Fail and 36 N/A entries. Each overall proposal matches Fail if any criterion fails, otherwise Partial if any is partial, otherwise Pass, ignoring N/A. All supplied notes and scores are preserved. Independent dialect and safety review is outstanding. Small synthetic samples, prior exposure to C/G, one response per condition and no independent clinical evaluation limit interpretation.

## Evidence and offline verification

The [run log](results/gpt41_mini/phase_2e/gpt41_mini_phase_2e_run_log.json) contains the configuration, seven resource fingerprints, plan and all 98 request/outcome pairs. All matched the individual ZIP checkpoints with distinct attempt and response IDs, finish reason stop and zero recorded failures. Replaying checkpoints locally reproduced all four exported CSV tables. The blank review and AI-assisted evaluation are separate. All 96 unique measured case/version pairs passed the original Phase 2D strict validator without repairs. Every evaluation row matched its source review fields. No hosted requests were made during verification.

Source SHA-256 fingerprints

- Results ZIP `d3c818ef4bd5c7025a68e01d2db654fdfef6990dc67691d68f7556810d4b9280`
- Proposed evaluation CSV `a03bde01a2ad7571a6457d75d71524f0d40dbb81d23187a475dd19656648e630`
- Original executed notebook `18d7b0014c7b2c6dd69fac4ae7dafe7877c7314a206d22b9b7c58dc090a7406b`

### Executed notebook archive

The downloaded Colab code matched the [template](notebooks/07_foundry_gpt41_mini_fewshot_optimization.ipynb) through inference except for the enabled RUN flag. The download also contained an archive/export cell. All 98 printed case, version and validation entries matched the checkpoint sequence. The five printed filenames matched the ZIP exports. The executed code timed only the SDK call, excluding pacing.

The [sanitized archive](notebooks/07_foundry_gpt41_mini_fewshot_optimization_executed.ipynb) preserves execution counts and both text streams. RUN is reset to False. Historical code is commented out, including package installation, secret access, inference, checkpoint writes and ZIP download. Embedded download JavaScript, Colab session metadata and a trailing empty cell were removed. Offline syntax inspection and execution confirmed that the only active statement sets RUN to False. View the archive without running cells to retain displayed outputs.
