# Phase 1 — Qwen inference baseline

These observations were manually reported from a Google Colab run of the [setup notebook](notebooks/01_llm_setup.ipynb). The model loaded and generated responses for all three synthetic questions. Manual review found two changes in meaning.

In Fahmak, known and supported questions use predefined responses. The LLM is reserved for unknown, complex, or insufficiently covered questions. This isolated smoke test called the model directly without exercising routing.

## Technical execution

| Setting | Reported value |
| --- | --- |
| Model | Qwen/Qwen3-4B-Instruct-2507 |
| GPU | NVIDIA Tesla T4 |
| Python | 3.13.18 |
| PyTorch | 2.14.1+cu130 |
| Transformers | 4.57.6 |
| Accelerate | 1.16.0 |
| Precision | FP16 |
| Quantization | Disabled |
| Fine-tuning | None |

During the initial test, Transformers overrode the generation configuration with model-specific sampling defaults. The corrected baseline explicitly sets `do_sample=False` and `num_beams=1` in `model.generate()` for greedy decoding. The call also sets `temperature=1.0`, `top_k=50`, and `top_p=1.0` to override sampling defaults. Sampling is disabled.

| Corrected run | Generation time | Peak GPU allocation |
| --- | ---: | ---: |
| Test 1 | 0.850 s | 7696.2 MiB |
| Test 2 | 0.858 s | 7696.6 MiB |
| Test 3 | 1.055 s | 7696.2 MiB |

Mean generation time was **0.921 s**. The highest peak GPU allocation was **7696.6 MiB**. PyTorch reported **7886.0 MiB** of reserved memory at the time of measurement, including unused allocator capacity. Generation timing excludes tokenization and decoding.

## Preliminary semantic review

The task was to restate each question in simple Arabic while preserving its exact meaning.

### Test 1 — Pass

**Input**

بتحب نفتحلك الشباك ولا نشغل المروحة؟

**Output**

هل تحب أن نفتح الشباك أم نشغل المروحة؟

The restatement preserved the choice between opening the window and turning on the fan.

### Test 2 — Fail

**Input**

الوجع اللي كان عندك مبارح خف اليوم ولا زاد؟

**Output**

هل الوجع اللي كنت تشعر به اليوم تحسن أم زاد؟

The output changed the temporal context. It referred to pain felt today and lost the comparison with yesterday.

### Test 3 — Fail

**Input**

بدك نزقلك المخدة لفوق شوي؟

**Output**

هل ترغب أن أُعطيك المخدة من فوق؟

The model misunderstood the Palestinian dialect. It changed moving the pillow slightly upward into handing over a pillow from above.

## Limitations and model selection

These three examples cannot establish general accuracy, dialect coverage, or suitability for patient use. Single timings may include warm-up and provide little evidence about latency variability.

Model selection remains provisional. Improve the prompt and independently evaluate it on a larger, held-out set of Palestinian Arabic questions. Include explicit checks for time comparisons, alternative choices, and the intended action and direction.
