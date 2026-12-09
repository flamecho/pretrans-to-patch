#!/usr/bin/env python3
"""Verify a flat delivery ZIP against the files in a source directory.

This checks archive integrity, exact member coverage, sizes and SHA-256 values.
It does not parse an executable, inspect a patch payload, or prove runtime behavior.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Mapping


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_member_name(name: str) -> None:
    path = PurePosixPath(name)
    if (
        not name
        or "\\" in name
        or path.is_absolute()
        or len(path.parts) != 1
        or path.parts[0] in (".", "..")
        or ":" in name
    ):
        raise ValueError(f"unsafe or non-flat ZIP member path: {name!r}")


def verify_members(
    archive: zipfile.ZipFile,
    expected: Mapping[str, tuple[int, str]],
) -> list[dict[str, object]]:
    infos = archive.infolist()
    names = [info.filename for info in infos]
    folded = [name.casefold() for name in names]
    if len(set(names)) != len(names):
        raise ValueError("ZIP contains duplicate member names")
    if len(set(folded)) != len(folded):
        raise ValueError("ZIP contains case-colliding member names")
    if not names:
        raise ValueError("ZIP is empty")

    for info in infos:
        validate_member_name(info.filename)
        if info.is_dir() or stat.S_ISDIR(info.external_attr >> 16):
            raise ValueError(f"delivery ZIP must contain files only: {info.filename!r}")

    bad = archive.testzip()
    if bad is not None:
        raise ValueError(f"ZIP CRC check failed for {bad!r}")

    actual = set(names)
    wanted = set(expected)
    if actual != wanted:
        missing = sorted(wanted - actual)
        extra = sorted(actual - wanted)
        raise ValueError(f"ZIP member set differs; missing={missing!r}, extra={extra!r}")

    results: list[dict[str, object]] = []
    for info in infos:
        data = archive.read(info)
        expected_size, expected_hash = expected[info.filename]
        actual_hash = sha256(data)
        if len(data) != expected_size:
            raise ValueError(
                f"size mismatch for {info.filename!r}: "
                f"expected {expected_size}, got {len(data)}"
            )
        if actual_hash != expected_hash:
            raise ValueError(f"SHA-256 mismatch for {info.filename!r}")
        results.append(
            {"name": info.filename, "size": len(data), "sha256": actual_hash}
        )
    return results


def expected_from_directory(root: Path) -> dict[str, tuple[int, str]]:
    if not root.is_dir():
        raise ValueError(f"source directory does not exist: {root}")
    entries = list(root.iterdir())
    if not entries:
        raise ValueError(f"source directory is empty: {root}")
    if any(entry.is_dir() for entry in entries):
        raise ValueError("source directory must be flat and contain files only")

    result: dict[str, tuple[int, str]] = {}
    for entry in entries:
        if not entry.is_file():
            raise ValueError(f"source entry is not a regular file: {entry}")
        data_hash = hashlib.sha256()
        with entry.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                data_hash.update(block)
        result[entry.name] = (entry.stat().st_size, data_hash.hexdigest())
    return result


def verify_bundle(zip_path: Path, source_dir: Path) -> dict[str, object]:
    expected = expected_from_directory(source_dir)
    with zipfile.ZipFile(zip_path, "r") as archive:
        members = verify_members(archive, expected)
    return {
        "status": "PASS",
        "archive": str(zip_path.resolve()),
        "source_directory": str(source_dir.resolve()),
        "member_count": len(members),
        "members": members,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="flat delivery ZIP")
    parser.add_argument("source_dir", type=Path, help="directory holding the exact files to package")
    args = parser.parse_args()
    try:
        report = verify_bundle(args.archive, args.source_dir)
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as error:
        print(json.dumps({"status": "FAIL", "error": str(error)}, ensure_ascii=False))
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
