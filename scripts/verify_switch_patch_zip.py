#!/usr/bin/env python3
"""Verify a Switch patch ZIP and its SHA256SUMS.txt without extracting it."""

import argparse
import hashlib
import json
import re
import sys
import zipfile

HASH_LINE = re.compile(r"^([0-9a-fA-F]{64})  (.+)$")


class AuditError(Exception):
    pass


def safe_member_name(name):
    member = name[:-1] if name.endswith("/") else name
    if not member or "\\" in member or member.startswith("/"):
        return False
    return all(part and part not in {".", ".."} for part in member.split("/"))


def read_manifest(data, manifest_member):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise AuditError(f"Manifest is not UTF-8: {error}") from error
    entries = {}
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line:
            continue
        match = HASH_LINE.fullmatch(line)
        if not match:
            raise AuditError(f"Invalid manifest line {line_number}")
        digest, member = match.groups()
        if member == manifest_member or not safe_member_name(member):
            raise AuditError(f"Unsafe or self-referential member on line {line_number}: {member}")
        if member in entries:
            raise AuditError(f"Duplicate manifest entry: {member}")
        entries[member] = digest.lower()
    if not entries:
        raise AuditError("Manifest contains no file entries")
    return entries


def verify(archive, manifest_member, scope_prefixes):
    try:
        package = zipfile.ZipFile(archive)
    except (OSError, zipfile.BadZipFile) as error:
        raise AuditError(f"Cannot open ZIP: {error}") from error
    with package as zip_file:
        infos = zip_file.infolist()
        names = [item.filename for item in infos]
        if len(names) != len(set(names)):
            raise AuditError("ZIP contains duplicate member names")
        unsafe = [name for name in names if not safe_member_name(name.rstrip("/"))]
        if unsafe:
            raise AuditError(f"ZIP contains unsafe member names: {unsafe[:5]}")
        corrupt_member = zip_file.testzip()
        if corrupt_member:
            raise AuditError(f"ZIP CRC check failed: {corrupt_member}")
        files = {item.filename for item in infos if not item.is_dir()}
        if manifest_member not in files:
            raise AuditError(f"Missing manifest member: {manifest_member}")
        manifest = read_manifest(zip_file.read(manifest_member), manifest_member)
        missing = sorted(set(manifest) - files)
        if missing:
            raise AuditError(f"Manifest refers to missing files: {missing[:5]}")
        scoped = {name for name in files if name != manifest_member and
                  any(name.startswith(prefix) for prefix in scope_prefixes)}
        if not scoped:
            raise AuditError(f"No files matched required scope prefixes: {scope_prefixes}")
        unlisted = sorted(scoped - set(manifest))
        out_of_scope = sorted(set(manifest) - scoped)
        if unlisted or out_of_scope:
            raise AuditError(f"Manifest coverage mismatch; unlisted={unlisted[:5]}, out_of_scope={out_of_scope[:5]}")
        for member, expected in sorted(manifest.items()):
            actual = hashlib.sha256(zip_file.read(member)).hexdigest()
            if actual != expected:
                raise AuditError(f"SHA-256 mismatch for {member}: expected {expected}, got {actual}")
        return {
            "archive": str(archive),
            "zip_members": len(names),
            "hashed_payloads": len(manifest),
            "scope_prefixes": scope_prefixes,
            "status": "PASS",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("--manifest-member", default="SHA256SUMS.txt")
    parser.add_argument("--scope-prefix", action="append", dest="scope_prefixes")
    args = parser.parse_args()
    prefixes = args.scope_prefixes or ["atmosphere/"]
    try:
        result = verify(args.archive, args.manifest_member, prefixes)
    except AuditError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
