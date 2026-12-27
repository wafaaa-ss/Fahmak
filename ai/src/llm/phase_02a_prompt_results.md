# Phase 2A — Zero-shot prompt comparison

The improved Arabic system prompt (V1) produced a limited semantic improvement over the Phase 1 prompt (V0). V1 earned one additional Pass overall, but two of its three passes came from copying the input. The experiment did not establish sufficient reliability for Fahmak. **Qwen3-4B remains an experimental candidate.**

## Experiment

The [Phase 2A notebook](notebooks/02_prompt_engineering.ipynb) ran successfully in Google Colab on an NVIDIA Tesla T4 using `Qwen/Qwen3-4B-Instruct-2507` in FP16. Both prompts used the same model and greedy decoding settings. V0 used the original user instruction. V1 placed the rules in a separate Arabic system message and supplied the original question as the user message.

The experiment tested question reformulation in isolation. R01–R03 repeat the Phase 1 regression cases. D01–D08 are additional synthetic diagnostic cases. The following manually reported observations describe these 11 development cases only. They cannot establish general model accuracy or performance on dynamic response generation.

## Manual review

| Case | V0 | V1 |
| --- | --- | --- |
| R01 | Pass | Pass |
| R02 | Fail | Pass — meaning preserved, but input copied |
| R03 | Fail | Fail |
| D01 | Partial | Fail |
| D02 | Fail | Fail |
| D03 | Fail | Pass — meaning preserved, but input copied |
| D04 | Pass | Fail |
| D05 | Fail | Fail |
| D06 | Fail | Fail |
| D07 | Fail | Fail |
| D08 | Fail | Partial |

### Semantic preservation and expected behavior

| Prompt | Pass | Partial | Fail |
| --- | ---: | ---: | ---: |
| V0 | 2 | 1 | 8 |
| V1 | 3 | 1 | 7 |

**Semantic preservation and simplification are separate judgments.** A reformulation must retain the intended meaning. Successful simplification also requires making the wording easier to understand. V1 preserved meaning on R02 and D03 by repeating the input unchanged. Both retain their reported semantic Pass, but neither counts as successful simplification.

The two changes from Fail to Pass were both copied inputs. V1 also improved from Fail to Partial on D08, while D01 fell from Partial to Fail and D04 fell from Pass to Fail.

### Observed failure categories

- Misunderstanding Palestinian dialect
- Losing temporal context
- Reversing speaker roles
- Distorting negation or actions
- Misidentifying family relationships
- Copying the input instead of simplifying it
- Failing to request clarification

## Generation time and GPU memory

| Manually reported metric | V0 | V1 |
| --- | ---: | ---: |
| Mean generation time, all 11 cases | 1.672 s | 1.217 s |
| Mean generation time, excluding R01 | 1.076 s | 1.240 s |
| Highest peak allocated GPU memory | 7697.4 MiB | 7735.0 MiB |

V0 ran first on R01, so GPU warm-up may have increased its first generation time. V1 had the lower mean across all cases, while V0 had the lower mean when R01 was excluded for both prompts. This reversal makes the timing comparison sensitive to the first case. The run alone cannot confirm the cause or establish a consistent speed advantage.

## Next experiment

Test few-shot prompting with independent examples kept separate from these development questions. If performance remains inadequate, compare alternative LLMs on fresh evaluation cases and on Fahmak’s actual dynamic response-generation task.
