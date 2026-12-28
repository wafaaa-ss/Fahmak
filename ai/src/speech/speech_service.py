"""Offline-capable Fahmak V1 inference. Weights must be installed separately."""
import json
from pathlib import Path
import subprocess
import shutil
import threading

from .evidence import LIMIT, decode, differences, inspect_generation

MODEL_ID = "oddadmix/whisper-large-v3-turbo-arabic-dialectal-v2"
DEFAULT_ADAPTER = Path(__file__).resolve().parents[2] / "models" / "fahmak_v1" / "adapter"


def decode_audio(path):
    """Decode a local, self-contained recording, without network protocols."""
    if not path.is_file():
        raise FileNotFoundError("Recording unavailable.")
    executable = shutil.which("ffmpeg")
    if not executable:
        from imageio_ffmpeg import get_ffmpeg_exe
        executable = get_ffmpeg_exe()
    try:
        audio = subprocess.run(
            [executable, "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
             "-i", str(path), "-t", "31", "-vn", "-f", "f32le", "-ar", "16000",
             "-ac", "1", "pipe:1"],
            capture_output=True, check=True, timeout=60)
    except subprocess.CalledProcessError:
        raise ValueError("Unable to decode recording.") from None
    except subprocess.TimeoutExpired:
        raise TimeoutError("Audio decoding timed out.") from None
    except OSError:
        raise RuntimeError("FFmpeg unavailable.") from None
    if not audio.stdout or len(audio.stdout) > 30 * 16000 * 4:
        raise ValueError("Record one non-empty question of at most 30 seconds.")
    return audio.stdout


def verify_adapter(model, path):
    from peft import get_peft_model_state_dict
    from safetensors.torch import load_file
    import torch

    saved = load_file(str(path / "adapter_model.safetensors"))
    loaded = get_peft_model_state_dict(model, save_embedding_layers=False)
    if not saved or saved.keys() != loaded.keys() or model.active_adapter != "default":
        raise ValueError("Missing, unexpected or inactive LoRA weights.")
    for key, tensor in loaded.items():
        original = saved[key]
        if not torch.isfinite(original).all() or not torch.equal(
                tensor.detach().cpu(), original.to(tensor.dtype)):
            raise ValueError(f"Invalid LoRA tensor: {key}")
    if not any(t.count_nonzero() for k, t in saved.items() if "lora_B" in k):
        raise ValueError("No trained LoRA updates found.")
    return len(saved)


class SpeechService:
    def __init__(self, adapter_path=DEFAULT_ADAPTER, local_files_only=False):
        self.adapter_path = Path(adapter_path)
        self.local_files_only = local_files_only
        self._model = None
        self._lock = threading.Lock()

    def load(self):
        """Warm up once per worker before accepting questions."""
        with self._lock:
            self._load()

    def _load(self):
        if self._model is not None:
            return
        path = self.adapter_path
        for name in ("adapter_config.json", "adapter_model.safetensors", "tokenizer.json",
                     "tokenizer_config.json", "processor_config.json"):
            if not (path / name).is_file():
                raise FileNotFoundError(f"Missing Fahmak V1 file: {name}")
        config = json.loads((path / "adapter_config.json").read_text(encoding="utf-8"))
        if config.get("base_model_name_or_path") != MODEL_ID or config.get("peft_type") != "LORA":
            raise ValueError("Wrong base model or PEFT type.")
        if config.get("r") != 8 or set(config.get("target_modules") or []) != {"q_proj", "v_proj"}:
            raise ValueError("Unexpected Fahmak V1 rank or target modules.")
        import numpy as np
        import torch
        from transformers import WhisperProcessor, WhisperForConditionalGeneration
        from peft import PeftModel
        self._np, self._torch = np, torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.dtype = torch.float16 if self.device == "cuda" else torch.float32
        base = WhisperForConditionalGeneration.from_pretrained(
            MODEL_ID, dtype=self.dtype, low_cpu_mem_usage=True,
            local_files_only=self.local_files_only).to(self.device)
        processor = WhisperProcessor.from_pretrained(str(path), local_files_only=True)
        extractor = processor.feature_extractor
        if (extractor.sampling_rate != 16000 or extractor.feature_size != base.config.num_mel_bins
                or len(processor.tokenizer) != base.config.vocab_size
                or processor.tokenizer.convert_tokens_to_ids("<|ar|>") !=
                base.generation_config.lang_to_id["<|ar|>"]):
            raise ValueError("Processor or Arabic tokenizer incompatible with base model.")
        model = PeftModel.from_pretrained(base, str(path), is_trainable=False)
        model.eval()
        self.adapter_tensor_count = verify_adapter(model, path)
        self._processor, self._model = processor, model

    def transcribe_raw(self, audio_path):
        return self._decode(audio_path, False)

    def transcribe_with_evidence(self, audio_path):
        return self._decode(audio_path, True)

    def _decode(self, audio_path, collect):
        path = Path(audio_path).resolve()
        pcm = decode_audio(path)
        with self._lock:
            self._load()
            waveform = self._np.frombuffer(pcm, dtype="<f4").copy()
            if not self._np.isfinite(waveform).all() or not waveform.any():
                raise ValueError("Silent or invalid recording.")
            inputs = self._processor(waveform, sampling_rate=16000,
                                     return_tensors="pt", return_attention_mask=True)
            with self._torch.inference_mode():
                kwargs = dict(
                    input_features=inputs.input_features.to(self.device, dtype=self.dtype),
                    attention_mask=inputs.attention_mask.to(self.device),
                    language="ar", task="transcribe", max_new_tokens=LIMIT)
                if not collect:
                    return decode(self._processor, self._model.generate(**kwargs, num_beams=1))
                try:
                    output = self._model.generate(**kwargs, num_beams=1,
                                                  return_dict_in_generate=True, output_scores=True)
                except (TypeError, ValueError, NotImplementedError):
                    tokens = self._model.generate(**kwargs, num_beams=1)
                    return decode(self._processor, tokens), dict(available=False,
                                                                  reason="unsupported_scores")
                raw, evidence = inspect_generation(self._processor, output)
                if evidence.get("uncertain_spans") and not evidence["possible_truncation"]:
                    try:
                        beam = self._model.generate(**kwargs, num_beams=3)
                        alt = decode(self._processor, beam)
                        evidence["beam_checked"] = True
                        if not alt or "�" in alt or beam.shape[-1] >= LIMIT:
                            evidence["beam_error"] = "incomplete_beam"
                        elif alt != raw:
                            evidence["alternatives"].append(alt)
                            evidence["beam_edits"] = differences(raw, alt)
                    except (RuntimeError, ValueError, TypeError, NotImplementedError) as error:
                        evidence["beam_error"] = type(error).__name__
                return raw, evidence

    def process_audio(self, audio_path, call_llm=None, *, shadow=True):
        if call_llm is None:
            raw, evidence = self.transcribe_raw(audio_path), None
        else:
            raw, evidence = self.transcribe_with_evidence(audio_path)
        return review_transcript(raw, "fahmak-v1", call_llm, evidence, shadow=shadow)


def review_transcript(raw, model, call_llm=None, evidence=None, *, shadow=True):
    from .semantic_validation import validate_semantics
    result = validate_semantics(raw, evidence, call_llm, shadow=shadow)
    result["model"] = model
    return result
