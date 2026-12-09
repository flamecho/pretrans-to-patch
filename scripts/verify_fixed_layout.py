"""Read-only streaming proof for a fixed-size binary with approved edit ranges.

Manifest: {"source_sha256": optional_hex,
           "regions": [{"id": "member", "offset": 123, "size": 45,
                        "sha256": "hash of candidate range"}]}
Ranges must come from a title-specific layout audit. This does not parse ISOs,
approve offsets or write patches. Requires no game data or third-party modules.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def checked_hash(value: str) -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise ValueError("Expected a 64-character SHA-256")
    try:
        bytes.fromhex(value)
    except ValueError as exc:
        raise ValueError("Invalid SHA-256") from exc
    if any(c not in "0123456789abcdefABCDEF" for c in value):
        raise ValueError("Invalid SHA-256")
    return value.lower()


def verify(source: Path, candidate: Path, manifest: dict, block_size: int = 8 * 1024 * 1024) -> dict:
    source, candidate = Path(source).resolve(), Path(candidate).resolve()
    if source == candidate or source.samefile(candidate):
        raise ValueError("Source and candidate must be distinct files")
    if isinstance(block_size, bool) or not isinstance(block_size, int) or block_size <= 0:
        raise ValueError("Invalid comparison block size")
    source_size = source.stat().st_size
    if candidate.stat().st_size != source_size:
        raise ValueError("Candidate length differs from source")
    source_identity = manifest.get("source_sha256")
    if source_identity is not None:
        source_identity = checked_hash(source_identity)
    regions = manifest.get("regions")
    if not isinstance(regions, list):
        raise ValueError("Manifest requires a regions list")
    prepared, ids = [], set()
    for row in regions:
        name, start, size = row["id"], row["offset"], row["size"]
        if not isinstance(name, str) or not name or name in ids:
            raise ValueError("Region IDs must be unique nonempty strings")
        if type(start) is not int or type(size) is not int or start < 0 or size <= 0:
            raise ValueError(f"Invalid range for {name}")
        if start + size > source_size:
            raise ValueError(f"Range outside source: {name}")
        prepared.append({"id": name, "offset": start, "size": size, "sha256": checked_hash(row["sha256"])})
        ids.add(name)
    prepared.sort(key=lambda row: row["offset"])
    for left, right in zip(prepared, prepared[1:]):
        if left["offset"] + left["size"] > right["offset"]:
            raise ValueError(f"Overlapping ranges: {left['id']} / {right['id']}")
    before_stat, after_stat = source.stat(), candidate.stat()
    src_digest, dst_digest = hashlib.sha256(), hashlib.sha256()
    untouched, cursor = 0, 0
    spans = []
    for row in prepared:
        if cursor < row["offset"]:
            spans.append((cursor, row["offset"] - cursor, None))
        spans.append((row["offset"], row["size"], row))
        cursor = row["offset"] + row["size"]
    if cursor < source_size:
        spans.append((cursor, source_size - cursor, None))
    with source.open("rb") as original, candidate.open("rb") as patched:
        for offset, length, row in spans:
            digest = hashlib.sha256()
            read = 0
            while read < length:
                amount = min(block_size, length - read)
                a, b = original.read(amount), patched.read(amount)
                if len(a) != amount or len(b) != amount:
                    raise ValueError("Short read or file changed during verification")
                src_digest.update(a)
                dst_digest.update(b)
                if row is None:
                    if a != b:
                        raise ValueError(f"Unexpected change outside approved ranges near 0x{offset + read:X}")
                    untouched += amount
                else:
                    digest.update(b)
                read += amount
            if row is not None and digest.hexdigest() != row["sha256"]:
                raise ValueError(f"Candidate range hash mismatch: {row['id']}")
        if original.read(1) or patched.read(1):
            raise ValueError("Input length changed during verification")
    for path, saved in ((source, before_stat), (candidate, after_stat)):
        current = path.stat()
        if (current.st_size, current.st_mtime_ns) != (saved.st_size, saved.st_mtime_ns):
            raise ValueError(f"Input changed during verification: {path}")
    if source_identity is not None and src_digest.hexdigest() != source_identity:
        raise ValueError("Source identity mismatch")
    return {
        "source": str(source), "candidate": str(candidate), "size": source_size,
        "source_sha256": src_digest.hexdigest(), "candidate_sha256": dst_digest.hexdigest(),
        "source_identity_checked": source_identity is not None,
        "approved_regions": prepared, "untouched_bytes_compared": untouched,
        "bytes_outside_approved_regions_identical": True,
        "runtime_tested": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = verify(args.source, args.candidate, json.loads(args.manifest.read_text(encoding="utf-8")))
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        with args.report.open("x", encoding="utf-8") as stream:
            stream.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
