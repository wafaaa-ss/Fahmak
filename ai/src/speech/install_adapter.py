"""Install the user's original trusted pilot ZIP into the ignored model folder."""
import argparse
import json
from pathlib import Path, PurePosixPath
import shutil
import tempfile
import zipfile
from .speech_service import MODEL_ID, DEFAULT_ADAPTER

def install(archive, dest=DEFAULT_ADAPTER):
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(f"{dest} already exists. No files overwritten.")
    with zipfile.ZipFile(archive) as z:
        configs = [n for n in z.namelist() if n == "adapter_config.json" or n.endswith("/adapter_config.json")]
        if len(configs) != 1:
            raise ValueError("Expected one adapter_config.json")
        name = configs[0]
        prefix = name[:-len("adapter_config.json")]
        config = json.loads(z.read(name))
        if config.get("base_model_name_or_path") != MODEL_ID or config.get("peft_type") != "LORA":
            raise ValueError("Wrong Fahmak V1 configuration.")
        if prefix + "adapter_model.safetensors" not in z.namelist():
            raise ValueError("LoRA weights missing.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            root = Path(temp) / "adapter"
            root.mkdir()
            for entry in z.infolist():
                if entry.is_dir() or not entry.filename.startswith(prefix):
                    continue
                rel = PurePosixPath(entry.filename[len(prefix):])
                if rel.is_absolute() or ".." in rel.parts or not rel.parts or any("\\" in part or ":" in part for part in rel.parts):
                    raise ValueError("Unsafe ZIP path")
                if prefix == "" and (len(rel.parts) != 1 or rel.name in {"manifest.csv", "pilot_config.json"}):
                    continue
                target = root.joinpath(*rel.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(entry) as src, target.open("wb") as out:
                    shutil.copyfileobj(src, out)
            root.rename(dest)
    print(f"Verified Fahmak V1 adapter installed: {dest}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("archive")
    args = ap.parse_args()
    install(args.archive)
