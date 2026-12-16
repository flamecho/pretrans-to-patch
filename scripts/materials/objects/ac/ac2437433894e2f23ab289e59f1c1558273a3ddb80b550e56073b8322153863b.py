from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zlib

from audit_addressables_crc_v2 import (
    AuditError,
    find_bundle_records,
    load_unityfs_payload,
    parse_catalog_header,
    resolve_bundle_file,
)


class BuildError(Exception):
    pass


def normalized_parts(path: str) -> tuple[str, ...]:
    normalized = path.replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    if any(part in ("", ".", "..") for part in parts):
        raise BuildError(f"invalid path components: {path}")
    return parts


def addressables_path(internal_id: str) -> tuple[str, ...]:
    normalized = internal_id.replace("\\", "/")
    runtime_marker = "{UnityEngine.AddressableAssets.Addressables.RuntimePath}"
    if runtime_marker in normalized:
        normalized = normalized.split(runtime_marker, 1)[1]
    else:
        normalized = normalized.split("?", 1)[0]
        if "://" in normalized:
            normalized = normalized.split("://", 1)[1]
            normalized = normalized.split("/", 1)[1] if "/" in normalized else ""
    normalized = normalized.lstrip("/")
    parts = normalized_parts(normalized)
    if not parts:
        raise BuildError(f"could not parse Addressables path: {internal_id}")
    return parts


def path_has_addressables_suffix(stage_path: Path, root: Path, expected: tuple[str, ...]) -> bool:
    relative = stage_path.relative_to(root).as_posix()
    actual = normalized_parts(relative)
    return len(actual) >= len(expected) and actual[-len(expected) :] == expected


def collect_staged_bundles(roots: list[Path]) -> list[dict]:
    staged = []
    seen_roots = set()
    for root_value in roots:
        root = root_value.resolve()
        if not root.is_dir():
            raise BuildError(f"staged RomFS root is not a directory: {root}")
        if root in seen_roots:
            raise BuildError(f"staged RomFS root was provided more than once: {root}")
        seen_roots.add(root)
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix.lower() == ".bundle":
                relative = path.relative_to(root).as_posix()
                staged.append(
                    {
                        "path": path.resolve(),
                        "root": root,
                        "relative_path": relative,
                        "bundle_name": path.name,
                    }
                )
    if not staged:
        raise BuildError("no staged .bundle files were found under the supplied roots")

    seen_stage_paths = {}
    for item in staged:
        key = item["relative_path"]
        if key in seen_stage_paths:
            raise BuildError(
                f"duplicate staged RomFS path across supplied roots: {item['relative_path']}"
            )
        seen_stage_paths[key] = item["path"]
    return staged


def matching_catalog_records(catalog: bytes, item: dict) -> tuple[list[dict], int]:
    try:
        records = find_bundle_records(catalog, item["bundle_name"])
    except AuditError as error:
        raise BuildError(str(error)) from error

    matching = []
    for record in records:
        try:
            expected_path = addressables_path(record["internal_id"])
        except BuildError:
            continue
        if expected_path[-1] != item["bundle_name"]:
            continue
        if path_has_addressables_suffix(item["path"], item["root"], expected_path):
            record = dict(record)
            record["addressables_path"] = "/".join(expected_path)
            matching.append(record)
    return matching, len(records)


def bundle_fingerprint(path: Path) -> dict:
    data = path.read_bytes()
    try:
        payload, inner_file_count = load_unityfs_payload(path)
    except (AuditError, OSError, ValueError) as error:
        raise BuildError(f"cannot read UnityFS data from {path}: {error}") from error
    return {
        "path": str(path.resolve()),
        "sha256": hashlib.sha256(data).hexdigest(),
        "file_size": len(data),
        "decompressed_block_bytes": len(payload),
        "payload_crc32": zlib.crc32(payload) & 0xFFFFFFFF,
        "inner_file_count": inner_file_count,
    }


def record_snapshot(record: dict) -> dict:
    return {
        "primary_key": record["primary_key"],
        "internal_id": record["internal_id"],
        "addressables_path": record.get("addressables_path"),
        "options_data_offset": record["options_data_offset"],
        "crc_field_offset": record["crc_field_offset"],
        "bundle_size_field_offset": record["bundle_size_field_offset"],
        "catalog_crc32": record["catalog_crc32"],
        "catalog_crc32_hex": record["catalog_crc32_hex"],
        "catalog_bundle_size": record["catalog_bundle_size"],
    }


def verify_catalog_bytes(original: bytes, candidate: bytes, writable_spans: set[int]) -> None:
    if len(original) != len(candidate):
        raise BuildError(
            f"candidate catalog size changed: original={len(original)}, candidate={len(candidate)}"
        )
    changed = [
        offset
        for offset, (left, right) in enumerate(zip(original, candidate))
        if left != right and offset not in writable_spans
    ]
    if changed:
        raise BuildError(f"candidate changed catalog bytes outside CRC/size fields: {changed[:8]}")


def build_candidate(
    original_catalog: bytes,
    original_bundle_root: Path,
    stage_roots: list[Path],
) -> tuple[bytes, dict]:
    original_header = parse_catalog_header(original_catalog)
    staged = collect_staged_bundles(stage_roots)
    baseline_cache = {}
    mapped_items = []
    unlisted_items = []
    assigned_option_offsets: dict[int, tuple[int, int]] = {}
    seen_addressables_paths = set()
    writable_spans: set[int] = set()
    candidate = bytearray(original_catalog)

    for item in staged:
        matching, basename_record_count = matching_catalog_records(original_catalog, item)
        if not matching:
            unlisted_items.append(
                {
                    "bundle_name": item["bundle_name"],
                    "staged_path": str(item["path"]),
                    "romfs_relative_path": item["relative_path"],
                    "catalog_records_for_basename": basename_record_count,
                    "status": "unlisted",
                    "reason": (
                        "no catalog record has this exact basename"
                        if basename_record_count == 0
                        else "basename exists, but Addressables path does not match"
                    ),
                }
            )
            continue

        mapped_path = matching[0]["addressables_path"]
        if any(record["addressables_path"] != mapped_path for record in matching):
            raise BuildError(
                f"ambiguous Addressables mapping for {item['relative_path']}: "
                f"{sorted({record['addressables_path'] for record in matching})}"
            )

        if mapped_path in seen_addressables_paths:
            raise BuildError(f"multiple staged files map to the same Addressables path: {mapped_path}")
        seen_addressables_paths.add(mapped_path)

        original_bundle = resolve_bundle_file(original_bundle_root, item["bundle_name"])
        original_fingerprint = baseline_cache.setdefault(
            original_bundle.resolve(), bundle_fingerprint(original_bundle)
        )
        stage_fingerprint = bundle_fingerprint(item["path"])

        for record in matching:
            if record["catalog_bundle_size"] != original_fingerprint["file_size"]:
                raise BuildError(
                    f"baseline size mismatch for {item['bundle_name']}: "
                    f"catalog={record['catalog_bundle_size']}, "
                    f"original={original_fingerprint['file_size']}"
                )
            if record["catalog_crc32"] != original_fingerprint["payload_crc32"]:
                raise BuildError(
                    f"baseline CRC mismatch for {item['bundle_name']}: "
                    f"catalog={record['catalog_crc32_hex']}, "
                    f"original payload=0x{original_fingerprint['payload_crc32']:08x}"
                )

            options_offset = record["options_data_offset"]
            updated_values = (stage_fingerprint["payload_crc32"], stage_fingerprint["file_size"])
            previous_values = assigned_option_offsets.get(options_offset)
            if previous_values is not None and previous_values != updated_values:
                raise BuildError(
                    f"conflicting staged values for catalog options record at {options_offset}"
                )
            assigned_option_offsets[options_offset] = updated_values
            crc_offset = record["crc_field_offset"]
            size_offset = record["bundle_size_field_offset"]
            candidate[crc_offset : crc_offset + 4] = stage_fingerprint["payload_crc32"].to_bytes(
                4, "little"
            )
            candidate[size_offset : size_offset + 4] = stage_fingerprint["file_size"].to_bytes(
                4, "little"
            )
            writable_spans.update(range(crc_offset, crc_offset + 4))
            writable_spans.update(range(size_offset, size_offset + 4))

        mapped_items.append(
            {
                "bundle_name": item["bundle_name"],
                "staged_path": str(item["path"]),
                "romfs_relative_path": item["relative_path"],
                "addressables_path": mapped_path,
                "catalog_records": [record_snapshot(record) for record in matching],
                "original": {
                    **original_fingerprint,
                    "catalog_baseline_matches": True,
                    "catalog_record_count": len(matching),
                },
                "staged": {
                    **stage_fingerprint,
                    "candidate_crc32_hex": f"0x{stage_fingerprint['payload_crc32']:08x}",
                },
                "changed": (
                    stage_fingerprint["payload_crc32"] != original_fingerprint["payload_crc32"]
                    or stage_fingerprint["file_size"] != original_fingerprint["file_size"]
                ),
                "status": "mapped",
            }
        )

    candidate_bytes = bytes(candidate)
    verify_catalog_bytes(original_catalog, candidate_bytes, writable_spans)

    for item in mapped_items:
        records = find_bundle_records(candidate_bytes, item["bundle_name"])
        expected_path = tuple(item["addressables_path"].split("/"))
        matched_candidate_records = []
        for record in records:
            try:
                record_path = addressables_path(record["internal_id"])
            except BuildError:
                continue
            if record_path == expected_path:
                matched_candidate_records.append(record)
        if len(matched_candidate_records) != len(item["catalog_records"]):
            raise BuildError(
                f"candidate re-read record count mismatch for {item['bundle_name']}: "
                f"expected={len(item['catalog_records'])}, "
                f"found={len(matched_candidate_records)}"
            )
        for record in matched_candidate_records:
            if (
                record["catalog_crc32"] != item["staged"]["payload_crc32"]
                or record["catalog_bundle_size"] != item["staged"]["file_size"]
            ):
                raise BuildError(f"candidate re-read failed for {item['bundle_name']}")
        item["candidate_record_count"] = len(matched_candidate_records)
        item["candidate_records_verified"] = True

    for item in unlisted_items:
        if item["status"] != "unlisted":
            raise BuildError(f"unexpected unlisted state for {item['bundle_name']}")
    if parse_catalog_header(candidate_bytes) != original_header:
        raise BuildError("candidate catalog header changed")

    report = {
        "status": "PASS",
        "mode": "non-final candidate only",
        "catalog_header": original_header,
        "original_catalog_bytes": len(original_catalog),
        "candidate_catalog_bytes": len(candidate_bytes),
        "catalog_bytes_changed": sum(
            left != right for left, right in zip(original_catalog, candidate_bytes)
        ),
        "crc_size_field_bytes_allowed_to_change": len(writable_spans),
        "staged_bundle_count": len(staged),
        "mapped_bundle_count": len(mapped_items),
        "updated_bundle_count": sum(item["changed"] for item in mapped_items),
        "unchanged_bundle_count": sum(not item["changed"] for item in mapped_items),
        "unlisted_bundle_count": len(unlisted_items),
        "catalog_candidate_re_read_verified": True,
        "only_crc_size_fields_changed": True,
        "mapped_bundles": mapped_items,
        "unlisted_bundles": unlisted_items,
    }
    return candidate_bytes, report


def write_new_file(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as output:
            output.write(data)
    except FileExistsError as error:
        raise BuildError(f"refusing to overwrite existing file: {path}") from error


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build and verify a non-final Addressables v2 catalog candidate from staged RomFS roots."
        )
    )
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--original-bundle-root", required=True, type=Path)
    parser.add_argument("--stage-root", required=True, action="append", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    try:
        catalog_path = args.catalog.resolve()
        original_root = args.original_bundle_root.resolve()
        output_path = args.output.resolve()
        report_path = args.report.resolve() if args.report else None
        stage_roots = [root.resolve() for root in args.stage_root]
        if not catalog_path.is_file():
            raise BuildError(f"catalog does not exist: {catalog_path}")
        if not original_root.is_dir():
            raise BuildError(f"original bundle root does not exist: {original_root}")
        if output_path == catalog_path:
            raise BuildError("candidate output must not overwrite the original catalog")
        if report_path is not None and report_path in (catalog_path, output_path):
            raise BuildError("report path must be distinct from catalog and candidate output")
        if output_path.exists():
            raise BuildError(f"refusing to overwrite existing file: {output_path}")
        if report_path is not None and report_path.exists():
            raise BuildError(f"refusing to overwrite existing report: {report_path}")
        for root in stage_roots:
            if output_path == root or root in output_path.parents:
                raise BuildError(f"candidate output must not be inside a staged RomFS root: {root}")

        original_catalog = catalog_path.read_bytes()
        candidate, report = build_candidate(original_catalog, original_root, stage_roots)
        report["catalog_path"] = str(catalog_path)
        report["original_bundle_root"] = str(original_root)
        report["stage_roots"] = [str(root) for root in stage_roots]
        report["candidate_path"] = str(output_path)

        write_new_file(output_path, candidate)
        persisted_candidate = output_path.read_bytes()
        if persisted_candidate != candidate:
            raise BuildError("written candidate differs from verified in-memory candidate")
        report["candidate_sha256"] = hashlib.sha256(persisted_candidate).hexdigest()
        report["candidate_file_re_read_verified"] = True

        report_bytes = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        if report_path is not None:
            write_new_file(report_path, report_bytes)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    except (BuildError, AuditError, OSError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
