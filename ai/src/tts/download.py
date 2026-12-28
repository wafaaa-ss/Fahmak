"""Download exactly the approved Nabra checkpoint and female voice."""

from huggingface_hub import hf_hub_download

from .engine import MODEL_DIR, MODEL_FILES, MODEL_ID, MODEL_REVISION


def main():
    for name in MODEL_FILES:
        hf_hub_download(
            MODEL_ID, name, revision=MODEL_REVISION, local_dir=MODEL_DIR, token=False
        )
    print(f"Nabra model and af_msa voice ready at {MODEL_DIR}")


if __name__ == "__main__":
    main()
