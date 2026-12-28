"""Short-form Whisper diagnostics. Scores are conditional on decoder history."""
from difflib import SequenceMatcher

LIMIT = 96
MARGIN = 1.5  # nats, exploratory trigger, not a calibrated threshold


def differences(before, after):
    return [dict(start=i, end=j, source=before[i:j], replacement=after[k:l])
            for op, i, j, k, l in SequenceMatcher(None, before, after,
                                                    autojunk=False).get_opcodes()
            if op != "equal"]


def decode(processor, tokens):
    return processor.batch_decode(tokens, skip_special_tokens=True,
                                  clean_up_tokenization_spaces=False)[0].strip()


def inspect_generation(processor, output):
    scores = getattr(output, "scores", None)
    tokenizer = processor.tokenizer
    raw = decode(processor, getattr(output, "sequences", output))
    if not scores:
        return raw, dict(available=False, reason="missing_scores")
    ids = output.sequences[0, -len(scores):].tolist()
    if len(ids) != len(scores) or decode(processor, [ids]) != raw:
        return raw, dict(available=False, reason="score_alignment")
    rows, spans, hypotheses = [], [], []
    for i, (step, chosen) in enumerate(zip(scores, ids)):
        values, indices = step[0].float().log_softmax(-1).topk(2)
        best, second = indices.tolist()
        if chosen != best:
            return raw, dict(available=False, reason="score_alignment")
        a, b = values.tolist()
        row = dict(step=i, token_id=chosen, logp=a)
        rows.append(row)
        if a - b <= MARGIN:
            row.update(runner_up=second, runner_up_logp=b)
            if chosen in tokenizer.all_special_ids or second in tokenizer.all_special_ids:
                spans.append(dict(step=i, boundary=True))
                continue
            alt = decode(processor, [ids[:i] + [second] + ids[i+1:]])
            if alt != raw and "�" not in alt:
                spans.append(dict(step=i, changes=differences(raw, alt)))
                hypotheses.append(alt)
            else:
                spans.append(dict(step=i, partial_token=True))
    return raw, dict(available=True, tokens=rows, uncertain_spans=spans,
                     token_probes=hypotheses,
                     possible_truncation=len(scores) >= LIMIT or ids[-1] != tokenizer.eos_token_id,
                     alternatives=[])
