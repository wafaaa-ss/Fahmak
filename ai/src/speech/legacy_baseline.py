"""Reviewable local correction candidates, based on observed ASR errors."""
import re

RULES = (
    (r"(وين\s+بتحس\s+)بال(?:رجعة|عجعة|واجع)", r"\1بالوجع", True),
    (r"((?:أخدت|اخدت|أخذت|اخذت)\s+)(?:ألويتك|الويتك|تلويتك)", r"\1أدويتك", False),
    (r"(بتحس\s+حالك\s+)كلكان", r"\1قلقان", False),
    (r"((?:أحسن|احسن).*?ولا\s+)أسود", r"\1أسوأ", True),
    (r"((?:جعان|جوعان)\s+ولا\s+مش\s+حابب\s+)تبكي", r"\1توكل", True),
    (r"حاسس\s+بمدوخة", "حاسس بدوخة", False),
)

def suggest_medical_correction(text):
    candidates, ambiguous = [], False
    for pattern, replace, uncertain in RULES:
        suggestion = re.sub(r"(?<!\w)" + pattern + r"(?!\w)", replace, text)
        if suggestion != text:
            if suggestion not in candidates:
                candidates.append(suggestion)
            ambiguous |= uncertain
    return {"raw_text": text, "suggestions": candidates, "ambiguous": ambiguous}

def decide_correction(result):
    raw, options = result["raw_text"], result["suggestions"]
    if not raw.strip() or result["ambiguous"] or len(options) > 1:
        text, decision = raw, "CLARIFY"
    elif len(options) == 1:
        text, decision = options[0], "CORRECTION_SUGGESTED"
    else:
        text, decision = raw, "NO_KNOWN_CORRECTION"
    return {"raw_text": raw, "text": text, "decision": decision,
            "suggestions": options, "ambiguous": result["ambiguous"],
            "requires_confirmation": True,
            "can_generate_options": False}
