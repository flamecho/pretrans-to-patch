#!/usr/bin/env python3
"""Read-only proof of approved Font.m_FontData in explicitly listed Unity bundles.

Requires UnityPy in the selected Python environment. The manifest is supplied by
a title adapter after resolving the active consumer and every font-bearing copy.
This helper does not discover those copies, decode glyphs, or test game runtime.
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import re
import zipfile
from pathlib import Path


class AuditError(ValueError):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise AuditError(message)


def checked_hash(value):
    require(isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value), "Expected lowercase SHA-256")
    return value


def safe_member(value):
    require(isinstance(value, str) and value and not value.startswith("/") and "\\" not in value, "Unsafe ZIP member")
    require(all(part and part not in {".", ".."} and ":" not in part for part in value.split("/")), "Unsafe ZIP member")
    return value


def object_map(environment):
    result = {}
    for obj in environment.objects:
        key = (obj.assets_file.name, obj.path_id)
        require(key not in result, f"Ambiguous serialized-file/path-ID identity: {key}")
        result[key] = obj
    return result


def verify_bundle(before, after, spec, *, loader=None):
    """Compare exact bundle bytes and all objects; permit only declared font data.

    spec: {member, baseline_sha256, candidate_sha256?, fonts:[
      {serialized_file, path_id, name?, font_sha256}
    ]}. Every Font object in this bundle must be listed, including unchanged ones.
    """
    member = safe_member(spec["member"])
    require(sha256(before) == checked_hash(spec["baseline_sha256"]), f"Wrong baseline bundle: {member}")
    if "candidate_sha256" in spec:
        require(sha256(after) == checked_hash(spec["candidate_sha256"]), f"Wrong candidate bundle: {member}")
    expected = {}
    require(isinstance(spec.get("fonts"), list) and spec["fonts"], f"No expected fonts: {member}")
    for entry in spec["fonts"]:
        require(isinstance(entry.get("serialized_file"), str) and entry["serialized_file"], "Missing serialized file name")
        require(type(entry.get("path_id")) is int, "Font path_id must be an integer")
        checked_hash(entry["font_sha256"])
        key = (entry["serialized_file"], entry["path_id"])
        require(key not in expected, f"Duplicate font selector: {member}:{key}")
        expected[key] = entry
    if loader is None:
        import UnityPy
        loader = UnityPy.load
    old = object_map(loader(before))
    new = object_map(loader(after))
    require(set(old) == set(new), f"Unity object identity set changed: {member}")
    actual_fonts = {key for key, obj in old.items() if obj.type.name == "Font"}
    require(actual_fonts == set(expected), f"Font inventory differs from manifest: {member}")
    report = []
    nonfonts = 0
    for key, original in old.items():
        candidate = new[key]
        require(original.type.name == candidate.type.name, f"Object type changed: {member}:{key}")
        if original.type.name != "Font":
            require(original.get_raw_data() == candidate.get_raw_data(), f"Unrelated object changed: {member}:{key}")
            nonfonts += 1
            continue
        # Copy only the top-level dictionary: the single removed field is
        # top-level and all remaining nested values are compared read-only.
        # Deep-copying millions of font-byte integers needlessly dominates a
        # full multi-bundle audit and does not strengthen the invariant.
        left = dict(original.read_typetree())
        right = dict(candidate.read_typetree())
        require("m_FontData" in left and "m_FontData" in right, f"No embedded font data: {member}:{key}")
        old_font = bytes(left.pop("m_FontData"))
        final_font = bytes(right.pop("m_FontData"))
        require(left == right, f"Other Font fields changed: {member}:{key}")
        entry = expected[key]
        if "name" in entry:
            require(right.get("m_Name") == entry["name"], f"Font name differs: {member}:{key}")
        require(sha256(final_font) == entry["font_sha256"], f"Font bytes differ from approval: {member}:{key}")
        report.append({
            "serialized_file": key[0], "path_id": key[1], "name": right.get("m_Name"),
            "font_bytes": len(final_font), "baseline_font_sha256": sha256(old_font),
            "font_sha256": sha256(final_font), "other_font_fields_unchanged": True,
        })
    return {
        "member": member, "objects": len(old), "unchanged_nonfont_objects": nonfonts,
        "fonts": report, "baseline_sha256": sha256(before), "candidate_sha256": sha256(after),
    }


def verify_archives(baseline_path, candidate_path, manifest):
    require(manifest.get("schema_version") == 1, "Unsupported manifest schema")
    bundles = manifest.get("bundles")
    require(isinstance(bundles, list) and bundles, "No declared bundles")
    members = [safe_member(row["member"]) for row in bundles]
    require(len(members) == len(set(members)), "Duplicate bundle members in manifest")
    results = []
    with zipfile.ZipFile(baseline_path) as baseline, zipfile.ZipFile(candidate_path) as candidate:
        for archive in (baseline, candidate):
            names = archive.namelist()
            require(len(names) == len(set(names)), "ZIP contains duplicate members")
        for row in bundles:
            member = row["member"]
            results.append(verify_bundle(baseline.read(member), candidate.read(member), row))
            gc.collect()
    return {
        "status": "PASS", "baseline_zip": str(baseline_path), "candidate_zip": str(candidate_path),
        "bundles_checked": len(results), "font_objects_checked": sum(len(row["fonts"]) for row in results),
        "bundles": results, "runtime_tested": False,
        "limits": "Only explicitly inventoried Font.m_FontData bundles; no consumer-discovery, glyph-coverage, atlas or runtime proof.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-zip", required=True, type=Path)
    parser.add_argument("--candidate-zip", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output and args.output.exists():
        parser.error("Refusing to overwrite an existing output report")
    try:
        report = verify_archives(args.baseline_zip, args.candidate_zip, json.loads(args.manifest.read_text(encoding="utf-8")))
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as stream:
                stream.write(text)
        print(text, end="")
    except (AuditError, KeyError, OSError, ValueError, zipfile.BadZipFile) as error:
        parser.exit(1, f"FAIL: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
