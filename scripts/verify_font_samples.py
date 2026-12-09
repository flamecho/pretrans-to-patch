#!/usr/bin/env python3
"""Read-only verification of approved native font byte spans in a ZIP/tree.

This checks sample-record identity, not character mapping, baseline geometry,
palette meaning, font coverage or game runtime. A title adapter supplies offsets
and hashes taken from independently decoded, approved native sample files.
"""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import re
import sys
import zipfile


class SampleAuditError(ValueError):
    pass


def safe_path(value):
    return (isinstance(value, str) and value != "" and "\\" not in value
            and ":" not in value and "\x00" not in value
            and not value.startswith("/")
            and all(part not in ("", ".", "..") for part in value.split("/")))


def check_hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value) is not None


def parse_manifest(path):
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise SampleAuditError(f"Cannot read sample manifest: {exc}") from exc
    if not isinstance(raw, dict) or raw.get("schema_version") != 1:
        raise SampleAuditError("Expected schema_version: 1")
    fonts = raw.get("fonts")
    if not isinstance(fonts, list) or not fonts:
        raise SampleAuditError("Expected nonempty fonts list")
    paths = set()
    for font in fonts:
        if not isinstance(font, dict) or not safe_path(font.get("path")):
            raise SampleAuditError("Invalid font member path")
        name = font["path"]
        if name.casefold() in paths:
            raise SampleAuditError(f"Duplicate/case-colliding font path: {name}")
        paths.add(name.casefold())
        if type(font.get("size")) is not int or font["size"] < 1:
            raise SampleAuditError(f"Invalid required font size: {name}")
        if "sha256" in font and not check_hash(font["sha256"]):
            raise SampleAuditError(f"Invalid optional font SHA-256: {name}")
        samples = font.get("samples")
        if not isinstance(samples, list) or not samples:
            raise SampleAuditError(f"No samples for {name}")
        ids = set()
        for record in samples:
            if not isinstance(record, dict):
                raise SampleAuditError(f"Invalid sample object: {name}")
            ident = record.get("id")
            if not isinstance(ident, str) or not ident or ident in ids:
                raise SampleAuditError(f"Invalid/duplicate sample id in {name}")
            ids.add(ident)
            offset, length = record.get("offset"), record.get("length")
            if (type(offset) is not int or type(length) is not int
                    or offset < 0 or length < 1 or offset + length > font["size"]):
                raise SampleAuditError(f"Invalid/out-of-bounds sample: {name} / {ident}")
            if not check_hash(record.get("sha256")):
                raise SampleAuditError(f"Invalid sample SHA-256: {name} / {ident}")
    return fonts


def check_font_stream(stream, size, font):
    name = font["path"]
    if size != font["size"]:
        raise SampleAuditError(f"Font size mismatch: {name}")
    if "sha256" in font:
        digest = hashlib.sha256()
        while block := stream.read(1024 * 1024):
            digest.update(block)
        if digest.hexdigest() != font["sha256"].lower():
            raise SampleAuditError(f"Font SHA-256 mismatch: {name}")
    for sample in font["samples"]:
        stream.seek(sample["offset"])
        remaining = sample["length"]
        digest = hashlib.sha256()
        while remaining:
            block = stream.read(min(remaining, 1024 * 1024))
            if not block:
                raise SampleAuditError(f"Short sample read: {name} / {sample['id']}")
            digest.update(block)
            remaining -= len(block)
        if digest.hexdigest() != sample["sha256"].lower():
            raise SampleAuditError(f"Approved sample changed: {name} / {sample['id']}")


def verify(source, manifest):
    fonts = parse_manifest(manifest)
    source = Path(source).resolve(strict=True)
    if source.is_dir():
        for font in fonts:
            target = source.joinpath(*PurePosixPath(font["path"]).parts).resolve(strict=True)
            if not target.is_relative_to(source) or not target.is_file():
                raise SampleAuditError(f"Font escapes source tree: {font['path']}")
            with target.open("rb") as stream:
                check_font_stream(stream, target.stat().st_size, font)
    else:
        try:
            with zipfile.ZipFile(source) as archive:
                names = archive.namelist()
                if len(names) != len({name.casefold() for name in names}):
                    raise SampleAuditError("ZIP contains duplicate/case-colliding paths")
                for font in fonts:
                    info = archive.getinfo(font["path"])
                    if info.is_dir():
                        raise SampleAuditError(f"Expected a font file: {font['path']}")
                    with archive.open(info) as stream:
                        check_font_stream(stream, info.file_size, font)
        except (zipfile.BadZipFile, KeyError) as exc:
            raise SampleAuditError(f"Cannot read required ZIP member: {exc}") from exc
    return {"status": "PASS", "source": str(source), "fonts": len(fonts),
            "approved_samples": sum(len(font["samples"]) for font in fonts),
            "checks": "native byte-span identity only; run title-specific mapping/layout/coverage and ZIP integrity checks separately"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="Final patch ZIP or native output directory")
    parser.add_argument("manifest", help="External UTF-8 approved-sample manifest")
    args = parser.parse_args()
    try:
        result = verify(args.source, args.manifest)
    except (OSError, SampleAuditError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
