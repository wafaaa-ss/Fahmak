"""Single-worker model coordination. Never load weights for health checks."""
from contextlib import nullcontext
import os
from pathlib import Path
from threading import Lock

from ai.src.classification.classifier import _pipeline, MODEL_PATH, CONFIG_DIR
from ai.src.embeddings.embedding_model import _encoder
from ai.src.speech.speech_service import MODEL_ID

LOW_MEMORY = os.getenv("FAHMAK_LOW_MEMORY") == "1"
_slot = Lock()


def model_slot():
    return _slot if LOW_MEMORY else nullcontext()


def transcribe(service, path):
    with model_slot():
        if not LOW_MEMORY:
            return service.process_audio(path)
        _encoder.cache_clear()
        _pipeline.cache_clear()
        try:
            return service.process_audio(path)
        finally:
            with service._lock:
                service._model = service._processor = None


def present(folder, *names):
    return all((folder / name).is_file() for name in names)


def cached(repo, *extras):
    home = Path(os.getenv("HF_HOME") or Path(os.getenv("XDG_CACHE_HOME") or Path.home() / ".cache") / "huggingface")
    hub = Path(os.getenv("HF_HUB_CACHE") or os.getenv("HUGGINGFACE_HUB_CACHE") or home / "hub")
    folder = hub / ("models--" + repo.replace("/", "--"))
    try:
        revision = (folder / "refs/main").read_text("ascii").strip()
        snapshot = folder / "snapshots" / revision
        return bool(revision) and present(snapshot, "config.json", *extras) and any(
            present(snapshot, name) for name in ("model.safetensors", "pytorch_model.bin"))
    except (OSError, UnicodeError):
        return False


def inventory(service, adapter):
    return dict(
        low_memory=LOW_MEMORY,
        whisper_base_cached=cached(MODEL_ID),
        adapter_present=present(adapter, "adapter_model.safetensors", "adapter_config.json",
                                "tokenizer.json", "tokenizer_config.json", "processor_config.json"),
        whisper_loaded=service._model is not None,
        e5_cached=cached("intfloat/multilingual-e5-base", "modules.json", "tokenizer.json",
                         "1_Pooling/config.json"),
        e5_loaded=bool(_encoder.cache_info().currsize),
        classifier_file_present=MODEL_PATH.is_file(),
        classifier_config_present=present(CONFIG_DIR, "intents.json", "intent_classifier_config.json"),
        classifier_loaded=bool(_pipeline.cache_info().currsize),
    )
