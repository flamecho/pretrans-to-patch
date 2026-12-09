"""Inspect a trusted locally built PyInstaller EXE without executing app code.

Manifest fields: embedded_payloads {archive_name: {size, sha256}},
required_members [], app_entry (default iso_patch_gui), required_strings [],
forbidden_strings []. Code strings match complete constants for required_strings;
forbidden_strings are substrings. Use the packaging Python version for marshal.
This is not a security scanner or a GUI/game runtime test.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import marshal
from pathlib import Path
from types import CodeType


def code_strings(code: CodeType):
    if not isinstance(code, CodeType):
        raise ValueError("Expected a Python code object")
    for item in code.co_consts:
        if isinstance(item, str):
            yield item
        elif isinstance(item, CodeType):
            yield from code_strings(item)


def check_strings(code: CodeType, required: list[str], forbidden: list[str]) -> None:
    strings = set(code_strings(code))
    missing = [value for value in required if value not in strings]
    found = [value for value in forbidden if any(value in item for item in strings)]
    if missing or found:
        raise ValueError(f"Code string mismatch; missing={missing!r}; forbidden={found!r}")


def verify(exe: Path, manifest: dict) -> dict:
    from PyInstaller.archive.readers import CArchiveReader

    exe = Path(exe).resolve()
    reader = CArchiveReader(str(exe))
    normalized = {}
    for name in reader.toc:
        key = name.replace("\\", "/")
        if key in normalized:
            raise ValueError(f"Ambiguous archive member: {key}")
        normalized[key] = name
    for name in manifest.get("required_members", []):
        if name.replace("\\", "/") not in normalized:
            raise ValueError(f"Missing required archive member: {name}")
    checked = {}
    payloads = manifest.get("embedded_payloads")
    if not isinstance(payloads, dict) or not payloads:
        raise ValueError("Manifest needs explicit embedded payloads")
    for name, expected in payloads.items():
        key = name.replace("\\", "/")
        if key not in normalized:
            raise ValueError(f"Missing payload: {key}")
        data = reader.extract(normalized[key])
        actual = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if actual != expected:
            raise ValueError(f"Payload identity mismatch: {key}")
        checked[key] = actual
    entry = manifest.get("app_entry", "iso_patch_gui").replace("\\", "/")
    if entry not in normalized:
        raise ValueError(f"Missing app entry: {entry}")
    # Read marshal only for our trusted build; never exec/eval the recovered code.
    code = marshal.loads(reader.extract(normalized[entry]))
    check_strings(code, manifest.get("required_strings", []), manifest.get("forbidden_strings", []))
    return {"exe": str(exe), "size": exe.stat().st_size,
            "sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
            "embedded_payloads": checked, "code_string_checks": "passed",
            "gui_runtime_tested": False, "game_runtime_tested": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = verify(args.exe, json.loads(args.manifest.read_text(encoding="utf-8")))
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        with args.report.open("x", encoding="utf-8") as stream:
            stream.write(text)
    print(text, end="")


if __name__ == "__main__":
    main()
