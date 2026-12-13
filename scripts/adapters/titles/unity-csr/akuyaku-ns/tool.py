#!/usr/bin/env python3
"""悪役令嬢は隣国の王太子に溺愛される: proved CSR command profile."""
from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import struct


def reader():
    path = Path(__file__).resolve().parents[3] / "csr_grouped.py"
    spec = importlib.util.spec_from_file_location("akuyaku_guarded_csr", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "rewrite"])
    parser.add_argument("source", type=Path, help="one extracted native .CSR member")
    parser.add_argument("--out", type=Path, required=True, help="new records JSON or rebuilt CSR file")
    parser.add_argument("--edits", type=Path, help="source/profile-bound csr-text-edits/1 JSON")
    args = parser.parse_args()
    if args.out.exists() or args.out.resolve() == args.source.resolve():
        parser.error("output must be a new file")
    try:
        codec = reader()
        profile = codec.load_json(Path(__file__).with_name("profile.json"))
        data = args.source.read_bytes()
        if args.action == "inspect":
            if args.edits is not None:
                parser.error("inspect does not accept --edits")
            parsed = codec.parse(data, profile)
            if codec._serialize(data, parsed, {}) != data:
                raise ValueError("no-op reconstruction differs")
            output = dict(schema="csr-records/1", source_sha256=codec.sha256(data),
                          profile_sha256=codec.profile_hash(profile), no_op_identical=True,
                          title="悪役令嬢は隣国の王太子に溺愛される", runtime_tested=False, **parsed)
            result = (json.dumps(output, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        else:
            if args.edits is None:
                parser.error("rewrite requires --edits")
            result = codec.rewrite(data, profile, codec.load_json(args.edits))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("xb") as stream:
            stream.write(result)
    except (ValueError, OSError, UnicodeError, struct.error) as error:
        parser.exit(1, f"CSR compatibility check failed: {error}\n")


if __name__ == "__main__":
    main()
