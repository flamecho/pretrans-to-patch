"""Resource-free behavior tests for approved font-record identity checks."""
from pathlib import Path
import argparse
from contextlib import nullcontext
import hashlib
import json
import tempfile
import zipfile
from verify_font_samples import verify, SampleAuditError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", help="Create and retain fixtures here, e.g. for later OS recycling")
    args = parser.parse_args()
    if args.workdir:
        target = Path(args.workdir).resolve()
        target.mkdir(parents=True, exist_ok=False)
        context = nullcontext(str(target))
    else:
        context = tempfile.TemporaryDirectory(prefix="approved-font-samples-")
    with context as temp:
        root = Path(temp)
        payload = b"HEAD" + bytes(range(32)) + b"TAIL"
        manifest = {"schema_version": 1, "fonts": [{"path": "data/font.bin", "size": len(payload), "samples": [{"id": "punctuation-record", "offset": 4, "length": 32, "sha256": hashlib.sha256(payload[4:36]).hexdigest()}]}]}
        spec = root / "samples.json"
        spec.write_text(json.dumps(manifest), encoding="utf-8")
        tree = root / "tree"
        (tree / "data").mkdir(parents=True)
        (tree / "data" / "font.bin").write_bytes(payload)
        archive = root / "valid.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("data/font.bin", payload)
        assert verify(tree, spec)["approved_samples"] == 1
        assert verify(archive, spec)["approved_samples"] == 1
        # Equal-sized byte drift must fail, independently of file length.
        (tree / "data" / "font.bin").write_bytes(payload[:8] + b"X" + payload[9:])
        try:
            verify(tree, spec)
        except SampleAuditError:
            pass
        else:
            raise AssertionError("Changed approved record accepted")
        for change in ({"offset": -1}, {"length": 0}, {"offset": 39}, {"offset": True}):
            modified = json.loads(json.dumps(manifest))
            modified["fonts"][0]["samples"][0].update(change)
            spec.write_text(json.dumps(modified), encoding="utf-8")
            try:
                verify(archive, spec)
            except SampleAuditError:
                pass
            else:
                raise AssertionError(f"Invalid sample accepted: {change}")
        modified = json.loads(json.dumps(manifest))
        modified["fonts"][0]["path"] = "../outside.bin"
        spec.write_text(json.dumps(modified), encoding="utf-8")
        try:
            verify(archive, spec)
        except SampleAuditError:
            pass
        else:
            raise AssertionError("Unsafe path accepted")
    print("PASS: ZIP/tree samples, same-size byte drift, invalid spans and unsafe paths")


if __name__ == "__main__":
    main()
