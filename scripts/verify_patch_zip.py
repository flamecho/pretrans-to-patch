#!/usr/bin/env python3
"""Read-only ZIP, payload-manifest, and SHA-256 verifier for native patch archives."""

import argparse
import hashlib
import json
import stat
import sys
import zipfile


class AuditError(Exception):
    pass


def safe_member_name(name):
    if not name or "\\" in name or name.startswith("/") or "\x00" in name:
        return False
    if len(name) >= 2 and name[1] == ":":
        return False
    parts = name.rstrip("/").split("/")
    return all(part and part not in {".", ".."} for part in parts)


def load_payloads(data, manifest_member):
    try:
        manifest = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AuditError(f"Manifest is not valid UTF-8 JSON: {error}") from error
    payloads = manifest.get("files", manifest.get("payloads"))
    if not isinstance(payloads, list) or not payloads:
        raise AuditError("Manifest needs a non-empty 'files' or 'payloads' array")
    entries = {}
    for index, item in enumerate(payloads):
        if not isinstance(item, dict):
            raise AuditError(f"Manifest payload {index} must be an object")
        name = item.get("path")
        digest = item.get("sha256")
        size = item.get("size")
        if not isinstance(name, str) or not safe_member_name(name):
            raise AuditError(f"Unsafe payload path at manifest index {index}: {name!r}")
        if name == manifest_member:
            raise AuditError("Manifest cannot hash itself")
        if not isinstance(digest, str) or len(digest) != 64 or any(character not in "0123456789abcdefABCDEF" for character in digest):
            raise AuditError(f"Invalid SHA-256 for {name}")
        if size is not None and (not isinstance(size, int) or size < 0):
            raise AuditError(f"Invalid payload size for {name}")
        if name in entries:
            raise AuditError(f"Duplicate manifest path: {name}")
        entries[name] = {"sha256": digest.lower(), "size": size}
    return entries


def verify(archive_path, manifest_member, scope_prefixes):
    try:
        archive = zipfile.ZipFile(archive_path, "r")
    except (OSError, zipfile.BadZipFile) as error:
        raise AuditError(f"Cannot open ZIP: {error}") from error
    with archive:
        infos = archive.infolist()
        names = [item.filename for item in infos]
        if len(names) != len(set(names)):
            raise AuditError("ZIP contains duplicate member names")
        casefolded = [name.casefold() for name in names]
        if len(casefolded) != len(set(casefolded)):
            raise AuditError("ZIP contains case-insensitive path collisions")
        unsafe = [item.filename for item in infos if not safe_member_name(item.filename)]
        if unsafe:
            raise AuditError(f"ZIP contains unsafe paths: {unsafe[:5]}")
        symlinks = [item.filename for item in infos if stat.S_ISLNK(item.external_attr >> 16)]
        if symlinks:
            raise AuditError(f"ZIP contains symlink entries: {symlinks[:5]}")
        corrupt = archive.testzip()
        if corrupt:
            raise AuditError(f"ZIP CRC check failed: {corrupt}")
        files = {item.filename for item in infos if not item.is_dir()}
        if manifest_member not in files:
            raise AuditError(f"Missing manifest member: {manifest_member}")
        payloads = load_payloads(archive.read(manifest_member), manifest_member)
        missing = sorted(set(payloads) - files)
        if missing:
            raise AuditError(f"Manifest refers to missing payloads: {missing[:5]}")
        if scope_prefixes:
            scoped = {name for name in files if name != manifest_member and any(name.startswith(prefix) for prefix in scope_prefixes)}
            if not scoped:
                raise AuditError(f"No files matched required scope prefixes: {scope_prefixes}")
            unlisted = sorted(scoped - set(payloads))
            if unlisted:
                raise AuditError(f"Scoped payloads missing from manifest: {unlisted[:5]}")
        else:
            unlisted = sorted(files - {manifest_member} - set(payloads))
            if unlisted:
                raise AuditError(f"ZIP files missing from manifest: {unlisted[:5]}")
        for name, expected in sorted(payloads.items()):
            digest_builder = hashlib.sha256()
            size = 0
            with archive.open(name, "r") as payload:
                while True:
                    block = payload.read(1024 * 1024)
                    if not block:
                        break
                    digest_builder.update(block)
                    size += len(block)
            digest = digest_builder.hexdigest()
            if digest != expected["sha256"]:
                raise AuditError(f"SHA-256 mismatch for {name}: expected {expected['sha256']}, got {digest}")
            if expected["size"] is not None and size != expected["size"]:
                raise AuditError(f"Size mismatch for {name}: expected {expected['size']}, got {size}")
        return {
            "archive": str(archive_path),
            "zip_members": len(names),
            "manifest_payloads": len(payloads),
            "scope_prefixes": scope_prefixes,
            "status": "PASS",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("--manifest-member", default="manifest.json")
    parser.add_argument("--scope-prefix", action="append", dest="scope_prefixes")
    args = parser.parse_args()
    try:
        result = verify(args.archive, args.manifest_member, args.scope_prefixes or [])
    except AuditError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
