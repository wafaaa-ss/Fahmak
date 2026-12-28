# Phase 2B — Few-shot reformulation results

The [Phase 2B notebook](notebooks/03_few_shot_prompting.ipynb) compared the Phase 2A zero-shot instructions (V1) with the same instructions plus eight independent demonstrations (V2). Both used Qwen/Qwen3-4B-Instruct-2507 in FP16 with greedy decoding. The comparison alternated the order of the prompts and excluded a separate warm-up.

## Manually reported development results

R01–R03 are Phase 1 regression cases. D01–D08 are Phase 2A diagnostics. N01–N04 were added in Phase 2B.

| Case | V1 | V2 |
| --- | --- | --- |
| R01 | Pass | Pass |
| R02 | Pass | Pass |
| R03 | Fail | Fail |
| D01 | Fail | Partial |
| D02 | Fail | Fail |
| D03 | Pass | Fail |
| D04 | Fail | Pass |
| D05 | Fail | Fail |
| D06 | Fail | Pass |
| D07 | Fail | Pass |
| D08 | Partial | Pass |
| N01 | Fail | Fail |
| N02 | Pass | Fail |
| N03 | Pass | Pass |
| N04 | Fail | Fail |

| Prompt | Pass | Partial | Fail |
| --- | ---: | ---: | ---: |
| V1 | 5 | 1 | 9 |
| V2 | 7 | 1 | 7 |

V2 gained passes on D04, D06, D07 and D08, but lost passes on D03 and N02. D01 moved from Fail to Partial. None of the four new cases improved. These 15 manual ratings describe development cases only and cannot establish general model accuracy.

**Preserving meaning does not guarantee successful simplification.** Copying a question can retain its meaning without making it easier to understand. The reported ratings do not establish how often either prompt simplified the wording.

## Reported performance

| Metric | V1 | V2 |
| --- | ---: | ---: |
| Mean generation latency | 1.053 s | 1.158 s |
| Mean input tokens | 228.3 | 537.3 |
| Peak allocated GPU memory | 7735.0 MiB | 7813.4 MiB |

The demonstrations added 309 input tokens on average. Mean latency increased by 0.105 seconds and peak allocation increased by 78.4 MiB.

## Conclusion

Few-shot prompting produced limited improvement and did not establish production reliability. Qwen3-4B remains experimental. The reformulation exercise leaves a separate question for Phase 2C: can the model generate relevant, safe choices directly from the original question?
