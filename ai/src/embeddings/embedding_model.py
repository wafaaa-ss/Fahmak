"""CPU inference for the exported E5 configuration."""
from functools import lru_cache
from math import isfinite


@lru_cache(maxsize=1)
def _encoder(name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(name, device="cpu")


def embed_question(text: str, config: dict):
    """Encode one normalized question as a single-row feature matrix."""
    encoder = _encoder(config["embedding_model"])
    features = encoder.encode(
        [config["embedding_prefix"] + text],
        normalize_embeddings=config["normalize_embeddings"],
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    if features.shape != (1, config["embedding_dimension"]) or not all(
        isfinite(x) for x in features[0]
    ):
        raise ValueError("Invalid E5 output")
    return features
