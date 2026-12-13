#!/usr/bin/env python3
"""List/extract a guarded regular-packed-file ASAR subset without execution.

Supports the two Chromium Pickle headers, zero-filled four-byte alignment,
UTF-8 JSON files tree, decimal offsets and optional SHA256 hexadecimal whole-file
and block hashes. Validates ALL member paths/extents before selection. Rejects
links, unpacked entries, unsupported fields/algorithms, overlapping payloads and
Windows-ambiguous names. Listing checks metadata, not payload integrity. Selected
payloads are verified before extraction; every output/manifest must be new.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import stat
import struct


MAX_HEADER_BYTES = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def load_header(archive: Path):
    size = archive.stat().st_size
    with archive.open("rb") as stream:
        prefix = stream.read(16)
        require(len(prefix) == 16, "ASAR is shorter than its header")
        size_payload, pickle_size, payload_size, string_size = struct.unpack("<4I", prefix)
        require(size_payload == 4, "Unexpected size Pickle payload")
        require(8 <= pickle_size <= MAX_HEADER_BYTES and pickle_size % 4 == 0,
                "Invalid/unsupported header Pickle size")
        require(payload_size + 4 == pickle_size and payload_size % 4 == 0,
                "Inconsistent header Pickle payload size")
        aligned = (4 + string_size + 3) & ~3
        require(aligned == payload_size, "String length does not match aligned Pickle payload")
        data_base = 8 + pickle_size
        require(data_base <= size, "ASAR header exceeds archive size")
        raw = stream.read(string_size)
        require(len(raw) == string_size, "Truncated ASAR JSON string")
        padding = stream.read(payload_size - 4 - string_size)
        require(not any(padding), "Nonzero Pickle padding is outside supported subset")
    root = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          ValueError(f"Nonfinite JSON value: {value}")))
    require(isinstance(root, dict) and set(root) == {"files"}, "Expected a files-only root object")
    return root, data_base


def _component(name):
    require(isinstance(name, str) and bool(name), "Empty/non-string member component")
    require(name not in {".", ".."} and not any(c in name for c in '/\\:<>"|?*')
            and not any(ord(c) < 32 for c in name) and not name.endswith((".", " ")),
            f"Unsafe/Windows-ambiguous member component: {name!r}")
    base = name.split(".", 1)[0].casefold()
    reserved = {"con", "prn", "aux", "nul", *(f"com{i}" for i in "123456789¹²³"),
                *(f"lpt{i}" for i in "123456789¹²³")}
    require(base not in reserved, f"Reserved Windows member component: {name!r}")
    return name


def _integrity(entry, name):
    integrity = entry.get("integrity")
    if "integrity" not in entry:
        return None
    require(isinstance(integrity, dict) and set(integrity) in
            ({"algorithm", "hash"}, {"algorithm", "hash", "blockSize", "blocks"}),
            f"Unsupported integrity fields: {name}")
    require(integrity.get("algorithm") == "SHA256", f"Unsupported integrity algorithm: {name}")
    valid_hash = lambda value: isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{64}", value) is not None
    require(valid_hash(integrity.get("hash")), f"Expected hexadecimal SHA256: {name}")
    if "blocks" in integrity:
        block_size = integrity["blockSize"]
        require(type(block_size) is int and block_size > 0, f"Invalid integrity block size: {name}")
        blocks = integrity["blocks"]
        require(isinstance(blocks, list) and all(valid_hash(value) for value in blocks),
                f"Invalid block hash list: {name}")
        require(len(blocks) == (entry["size"] + block_size - 1) // block_size,
                f"Block count/size mismatch: {name}")
    return integrity


def file_entries(root: dict):
    """Validate the entire tree, including unselected nodes; no silent skips."""
    result, seen = {}, set()

    def visit(node, prefix="", depth=0):
        require(depth <= 128, "Directory nesting exceeds guarded limit")
        require(isinstance(node, dict) and set(node) == {"files"}
                and isinstance(node["files"], dict), "Invalid directory object")
        for name, entry in node["files"].items():
            _component(name)
            path = f"{prefix}/{name}" if prefix else name
            require(path.casefold() not in seen, f"Case-colliding member path: {path}")
            seen.add(path.casefold())
            require(isinstance(entry, dict), f"Invalid member object: {path}")
            require("link" not in entry, f"Links are outside supported subset: {path}")
            require("unpacked" not in entry or (type(entry["unpacked"]) is bool and not entry["unpacked"]),
                    f"Unpacked entries are outside supported subset: {path}")
            if "files" in entry:
                visit(entry, path, depth + 1)
            else:
                require(set(entry) <= {"offset", "size", "executable", "integrity", "unpacked"},
                        f"Unsupported member fields: {path}")
                require(type(entry.get("size")) is int and entry["size"] >= 0,
                        f"Invalid member size: {path}")
                require(isinstance(entry.get("offset"), str) and
                        re.fullmatch(r"[0-9]+", entry["offset"]) is not None,
                        f"Expected decimal string offset: {path}")
                require("executable" not in entry or type(entry["executable"]) is bool,
                        f"Invalid executable flag: {path}")
                _integrity(entry, path)
                result[path] = entry
    visit(root)
    return result


def validate_extents(archive: Path, data_base: int, entries: dict):
    size = archive.stat().st_size
    require(type(data_base) is int and 0 <= data_base <= size, "Invalid payload base")
    nonempty = []
    for name, entry in entries.items():
        offset, length = int(entry["offset"]), entry["size"]
        require(offset <= size - data_base and length <= size - data_base - offset,
                f"Member extent exceeds ASAR: {name}")
        if length:
            nonempty.append((offset, offset + length, name))
    nonempty.sort()
    for previous, current in zip(nonempty, nonempty[1:]):
        require(current[0] >= previous[1], f"Overlapping packed members: {previous[2]}, {current[2]}")


def scan_member(archive: Path, data_base: int, name: str, entry: dict, sink=None):
    """Stream a selected payload; verify declared whole/block SHA256 if present."""
    validate_extents(archive, data_base, {name: entry})
    integrity = _integrity(entry, name)
    full, block = hashlib.sha256(), hashlib.sha256()
    block_size = integrity.get("blockSize") if integrity else None
    left, block_used, block_index = entry["size"], 0, 0
    with archive.open("rb") as stream:
        stream.seek(data_base + int(entry["offset"]))
        while left:
            amount = min(left, 65536, block_size - block_used if block_size else left)
            payload = stream.read(amount)
            require(len(payload) == amount, f"Short read: {name}")
            full.update(payload)
            if block_size:
                block.update(payload)
                block_used += len(payload)
            if sink is not None:
                sink.write(payload)
            left -= len(payload)
            if block_size and (block_used == block_size or left == 0):
                require(block.hexdigest() == integrity["blocks"][block_index].lower(),
                        f"ASAR SHA256 block mismatch: {name}")
                block, block_used, block_index = hashlib.sha256(), 0, block_index + 1
    digest = full.hexdigest()
    if integrity:
        require(digest == integrity["hash"].lower(), f"ASAR SHA256 mismatch: {name}")
    return digest


def member_bytes(archive: Path, data_base: int, name: str, entry: dict) -> bytes:
    sink = io.BytesIO()
    scan_member(archive, data_base, name, entry, sink)
    return sink.getvalue()


def _is_link(path):
    if path.is_symlink():
        return True
    try:
        return bool(getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    except FileNotFoundError:
        return False


def safe_target(root: Path, name: str) -> Path:
    require(isinstance(name, str) and bool(name) and not name.startswith("/"), "Unsafe member path")
    parts = name.split("/")
    for part in parts:
        _component(part)
    logical = PurePosixPath(name)
    require(not logical.is_absolute(), f"Absolute member path: {name}")
    root_abs = root.absolute()
    for existing in (root_abs, *root_abs.parents):
        require(not _is_link(existing), f"Output ancestor is a link/reparse point: {existing}")
    target = root_abs.joinpath(*parts)
    require(target.resolve().is_relative_to(root_abs.resolve()), f"Member escapes output root: {name}")
    for existing in (target, *target.parents):
        require(not _is_link(existing), f"Output path is a link/reparse point: {existing}")
        if existing == root_abs:
            break
    return target


def _preflight_new(path):
    require(not path.exists() and not _is_link(path), f"Output already exists: {path}")
    for parent in path.parents:
        require(not _is_link(parent), f"Output parent is a link/reparse point: {parent}")
        require(not parent.exists() or parent.is_dir(), f"Output parent is a file: {parent}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--prefix", action="append", default=[], help="member path prefix; repeatable")
    parser.add_argument("--suffix", action="append", default=[], help="member suffix; repeatable")
    parser.add_argument("--extract", type=Path, help="extract matches under this directory")
    parser.add_argument("--manifest", type=Path, help="new JSON manifest; never overwrites")
    args = parser.parse_args()
    try:
        root, data_base = load_header(args.archive)
        entries = file_entries(root)
        validate_extents(args.archive, data_base, entries)
        selected = [(name, entry) for name, entry in sorted(entries.items())
                    if (not args.prefix or any(name.startswith(p) for p in args.prefix))
                    and (not args.suffix or any(name.endswith(s) for s in args.suffix))]
        targets = {name: safe_target(args.extract, name) for name, _ in selected} if args.extract else {}
        for target in targets.values():
            _preflight_new(target)
        manifest_path = args.manifest.absolute() if args.manifest else None
        if manifest_path:
            _preflight_new(manifest_path)
            manifest_key = str(manifest_path.resolve()).casefold()
            for target in targets.values():
                require(manifest_key != str(target.resolve()).casefold(), "Manifest collides with extracted member")
                require(not manifest_path.resolve().is_relative_to(target.resolve())
                        and not target.resolve().is_relative_to(manifest_path.resolve()),
                        "Manifest collides with extraction directory structure")
        # Corrupt selected content must fail before any extraction/manifest write.
        digests = {name: scan_member(args.archive, data_base, name, entry) for name, entry in selected} if args.extract else {}
        manifest = []
        for name, entry in selected:
            row = {"member": name, "size": entry["size"], "offset": entry["offset"],
                   "integrity": entry.get("integrity"),
                   "integrity_status": "not_checked" if "integrity" in entry else "not_declared"}
            if args.extract:
                target = targets[name]
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    digest = scan_member(args.archive, data_base, name, entry, stream)
                require(digest == digests[name], "Archive payload changed during extraction")
                row.update(sha256=digest, output=str(target),
                           integrity_status="verified" if "integrity" in entry else "not_declared")
            manifest.append(row)
        if manifest_path:
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            with manifest_path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps({"archive": str(args.archive), "archive_bytes": args.archive.stat().st_size,
                          "data_base": data_base, "members_total": len(entries),
                          "members_selected": len(selected), "bytes_selected": sum(e["size"] for _, e in selected),
                          "all_member_metadata_validated": True,
                          "payload_integrity_checked": bool(args.extract)}, ensure_ascii=False))
        for row in manifest:
            print(f"{row['size']}\t{row['member']}")
    except (ValueError, OSError, UnicodeError, struct.error, RecursionError) as error:
        parser.exit(1, f"ASAR contract failed: {error}\n")


if __name__ == "__main__":
    main()
