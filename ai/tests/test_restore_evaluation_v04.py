"""Exercise a clean checkout with no ignored review files or model artifacts."""
from pathlib import Path

import pytest

from scripts.restore_evaluation_v04 import ROOT, TARGET, restore


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_portable_release(tmp_path: Path, ending: bytes):
    for item in ("v0.3/decision.json", "v0.4/summary.json", "v0.4/approved.csv",
                 "v0.4/asr_pending.csv", "v0.4/ambiguous.csv"):
        relative = Path("annotation_revisions") / item
        dest = tmp_path / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT / relative).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", ending))
    expected = "18a7f5ce9bcfbfbf74f8d51390a976af6d75febd4222c8f2139efdc190f62353"
    assert restore(tmp_path) == expected
    assert not (tmp_path / TARGET).exists()
    assert restore(tmp_path, write=True) == expected
    assert restore(tmp_path) == expected


def test_protect_existing_csv(tmp_path: Path):
    from scripts.restore_evaluation_v04 import reconstruct
    import unittest.mock as mock

    dest = tmp_path / TARGET
    dest.parent.mkdir(parents=True)
    dest.write_bytes(b"existing")
    with mock.patch("scripts.restore_evaluation_v04.reconstruct", return_value=reconstruct()):
        with pytest.raises(ValueError, match="Existing CSV differs"):
            restore(tmp_path, write=True)
    assert dest.read_bytes() == b"existing"
