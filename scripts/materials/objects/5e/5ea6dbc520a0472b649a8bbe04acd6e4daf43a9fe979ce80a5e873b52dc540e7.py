from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import sys
import zlib

import UnityPy
from UnityPy.files.BundleFile import BundleFile


CATALOG_MAGIC = 0x0DE38942
CATALOG_VERSION = 2
UNICODE_STRING_FLAG = 0x80000000
DYNAMIC_STRING_FLAG = 0x40000000
STRING_OFFSET_MASK = 0x3FFFFFFF
NULL_ID = 0xFFFFFFFF
HEADER = struct.Struct("<8I")
RESOURCE_LOCATION_DATA = struct.Struct("<7I")
OBJECT_TYPE_DATA = struct.Struct("<2I")
TYPE_DATA = struct.Struct("<2I")
ASSET_BUNDLE_OPTIONS = struct.Struct("<5I")
EXPECTED_OPTIONS_TYPE = "UnityEngine.ResourceManagement.ResourceProviders.AssetBundleRequestOptions"


class AuditError(Exception):
    pass


def read_u32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise AuditError(f"uint32 offset is out of bounds: {offset}")
    return struct.unpack_from("<I", data, offset)[0]


def read_auto_string(data: bytes, string_id: int) -> str | None:
    if string_id == NULL_ID:
        return None
    encoding = "utf-16-le" if string_id & UNICODE_STRING_FLAG else "ascii"
    offset = string_id & STRING_OFFSET_MASK if string_id & UNICODE_STRING_FLAG else string_id
    if offset < 4 or offset >= len(data):
        raise AuditError(f"string offset is out of bounds: {offset}")
    length = read_u32(data, offset - 4)
    if length > len(data) - offset:
        raise AuditError(f"string length is out of bounds: offset={offset}, length={length}")
    try:
        return data[offset : offset + length].decode(encoding)
    except UnicodeDecodeError as error:
        raise AuditError(f"invalid catalog string at {offset}: {error}") from error


def read_catalog_string(data: bytes, string_id: int, separator: str | None = None) -> str | None:
    if string_id == NULL_ID:
        return None
    if string_id & DYNAMIC_STRING_FLAG != DYNAMIC_STRING_FLAG:
        return read_auto_string(data, string_id)
    if separator is None:
        raise AuditError(f"dynamic string used without a separator: {string_id:#x}")

    offset = string_id & STRING_OFFSET_MASK
    parts = []
    visited = set()
    while offset != NULL_ID:
        if offset in visited:
            raise AuditError(f"cyclic dynamic string chain at {offset}")
        visited.add(offset)
        if offset + 8 > len(data):
            raise AuditError(f"dynamic string node is out of bounds: {offset}")
        part_id, next_offset = struct.unpack_from("<2I", data, offset)
        part = read_auto_string(data, part_id)
        if part is None:
            raise AuditError(f"null dynamic string part at {offset}")
        parts.append(part)
        offset = next_offset
    return separator.join(reversed(parts))


def find_all(data: bytes, needle: bytes) -> list[int]:
    positions = []
    offset = 0
    while True:
        offset = data.find(needle, offset)
        if offset < 0:
            return positions
        positions.append(offset)
        offset += 1


def parse_catalog_header(catalog: bytes) -> dict:
    if len(catalog) < HEADER.size:
        raise AuditError("catalog is shorter than the binary header")
    values = HEADER.unpack_from(catalog, 0)
    magic, version, keys_offset, id_offset, instance_provider, scene_provider, init_objects, build_hash = values
    if magic != CATALOG_MAGIC:
        raise AuditError(f"unexpected catalog magic: {magic:#010x}")
    if version != CATALOG_VERSION:
        raise AuditError(f"expected binary catalog version 2, found {version}")
    return {
        "magic": f"0x{magic:08x}",
        "version": version,
        "keys_offset": keys_offset,
        "id_offset": id_offset,
        "instance_provider_offset": instance_provider,
        "scene_provider_offset": scene_provider,
        "init_objects_offset": init_objects,
        "build_result_hash_offset": build_hash,
    }


def resolve_type_name(catalog: bytes, type_id: int) -> tuple[str | None, str | None]:
    if type_id + TYPE_DATA.size > len(catalog):
        raise AuditError(f"type data offset is out of bounds: {type_id}")
    assembly_id, class_id = TYPE_DATA.unpack_from(catalog, type_id)
    assembly = read_catalog_string(catalog, assembly_id, ".")
    class_name = read_catalog_string(catalog, class_id, ".")
    return assembly, class_name


def find_bundle_records(catalog: bytes, bundle_name: str) -> list[dict]:
    encoded_name = bundle_name.encode("ascii")
    string_offsets = [
        offset
        for offset in find_all(catalog, encoded_name)
        if offset >= 4
        and read_u32(catalog, offset - 4) == len(encoded_name)
    ]
    matches = []
    for string_offset in string_offsets:
        pointer = struct.pack("<I", string_offset)
        for location_offset in find_all(catalog, pointer):
            if location_offset + RESOURCE_LOCATION_DATA.size > len(catalog):
                continue
            fields = RESOURCE_LOCATION_DATA.unpack_from(catalog, location_offset)
            if fields[0] != string_offset:
                continue
            try:
                primary_key = read_catalog_string(catalog, fields[0])
                internal_id = read_catalog_string(catalog, fields[1], "/")
                provider = read_catalog_string(catalog, fields[2], ".")
            except AuditError:
                continue
            if primary_key != bundle_name or not internal_id or not internal_id.endswith(bundle_name):
                continue

            extra_data_offset = fields[5]
            if extra_data_offset == NULL_ID or extra_data_offset + OBJECT_TYPE_DATA.size > len(catalog):
                continue
            type_id, object_id = OBJECT_TYPE_DATA.unpack_from(catalog, extra_data_offset)
            try:
                type_assembly, options_type = resolve_type_name(catalog, type_id)
            except AuditError:
                continue
            if options_type != EXPECTED_OPTIONS_TYPE:
                continue
            if object_id + ASSET_BUNDLE_OPTIONS.size > len(catalog):
                continue

            hash_id, bundle_name_id, crc, bundle_size, common_id = ASSET_BUNDLE_OPTIONS.unpack_from(
                catalog, object_id
            )
            try:
                logical_bundle_name = read_catalog_string(catalog, bundle_name_id, "_")
            except AuditError:
                continue
            if hash_id + 16 > len(catalog):
                continue
            matches.append(
                {
                    "resource_location_offset": location_offset,
                    "primary_key": primary_key,
                    "internal_id": internal_id,
                    "provider": provider,
                    "extra_data_wrapper_offset": extra_data_offset,
                    "options_type_offset": type_id,
                    "options_type_assembly": type_assembly,
                    "options_type": options_type,
                    "options_data_offset": object_id,
                    "hash_data_offset": hash_id,
                    "hash_bytes_hex": catalog[hash_id : hash_id + 16].hex(),
                    "logical_bundle_name": logical_bundle_name,
                    "catalog_crc32": crc,
                    "catalog_crc32_hex": f"0x{crc:08x}",
                    "catalog_bundle_size": bundle_size,
                    "common_data_offset": common_id,
                    "crc_field_offset": object_id + 8,
                    "bundle_size_field_offset": object_id + 12,
                }
            )
    return matches


def find_bundle_record(catalog: bytes, bundle_name: str) -> dict:
    matches = find_bundle_records(catalog, bundle_name)
    if len(matches) != 1:
        raise AuditError(
            f"expected exactly one AssetBundleRequestOptions record for {bundle_name}, "
            f"found {len(matches)}"
        )
    return matches[0]


def load_unityfs_payload(bundle_path: Path) -> tuple[bytes, int]:
    captured_payloads = {}
    original_read_fs = BundleFile.read_fs

    def capture_read_fs(self, reader):
        directory_info, blocks_reader = original_read_fs(self, reader)
        captured_payloads[id(self)] = bytes(blocks_reader.bytes)
        return directory_info, blocks_reader

    BundleFile.read_fs = capture_read_fs
    try:
        environment = UnityPy.load(str(bundle_path))
    finally:
        BundleFile.read_fs = original_read_fs

    roots = [
        value
        for value in environment.files.values()
        if isinstance(value, BundleFile)
    ]
    if len(roots) != 1:
        raise AuditError(f"expected one root Unity bundle in {bundle_path}, found {len(roots)}")
    root = roots[0]
    if root.signature != "UnityFS":
        raise AuditError(f"expected UnityFS bundle in {bundle_path}, found {root.signature}")
    payload = captured_payloads.get(id(root))
    if payload is None:
        raise AuditError(f"UnityPy did not expose decompressed block data for {bundle_path}")
    return payload, len(root.files)


def resolve_bundle_file(bundle_root: Path, bundle_name: str) -> Path:
    if not bundle_root.exists():
        raise AuditError(f"bundle root does not exist: {bundle_root}")
    candidates = [
        path
        for path in bundle_root.rglob(bundle_name)
        if path.is_file()
    ]
    if len(candidates) != 1:
        raise AuditError(
            f"expected one file named {bundle_name} under {bundle_root}, found {len(candidates)}"
        )
    return candidates[0]


def names_from_manifest(path: Path) -> list[str]:
    value = json.loads(path.read_text(encoding="utf-8"))
    records = value.get("files")
    if not isinstance(records, list):
        raise AuditError(f"manifest has no files array: {path}")
    names = []
    path_keys = ("path", "romfs_path", "bundle_path", "addressables_path", "file")
    for record in records:
        if not isinstance(record, dict):
            continue
        candidate = next((record.get(key) for key in path_keys if isinstance(record.get(key), str)), None)
        if candidate:
            names.append(PurePosixPath(candidate.replace("\\", "/")).name)
    if not names:
        raise AuditError(f"manifest contains no recognizable bundle paths: {path}")
    return names


def audit_bundle(catalog: bytes, bundle_root: Path, bundle_name: str) -> dict:
    record = find_bundle_record(catalog, bundle_name)
    bundle_path = resolve_bundle_file(bundle_root, bundle_name)
    bundle_bytes = bundle_path.read_bytes()
    payload, inner_file_count = load_unityfs_payload(bundle_path)
    raw_crc = zlib.crc32(bundle_bytes) & 0xFFFFFFFF
    payload_crc = zlib.crc32(payload) & 0xFFFFFFFF
    size_matches = len(bundle_bytes) == record["catalog_bundle_size"]
    crc_matches = payload_crc == record["catalog_crc32"]
    raw_crc_matches = raw_crc == record["catalog_crc32"]
    return {
        "bundle_name": bundle_name,
        "bundle_path": str(bundle_path.resolve()),
        "bundle_sha256": hashlib.sha256(bundle_bytes).hexdigest(),
        "bundle_file_size": len(bundle_bytes),
        "unityfs_inner_file_count": inner_file_count,
        "unityfs_decompressed_block_bytes": len(payload),
        "catalog_record": record,
        "computed": {
            "compressed_file_crc32": raw_crc,
            "compressed_file_crc32_hex": f"0x{raw_crc:08x}",
            "unityfs_decompressed_block_crc32": payload_crc,
            "unityfs_decompressed_block_crc32_hex": f"0x{payload_crc:08x}",
        },
        "checks": {
            "catalog_size_matches_file": size_matches,
            "catalog_crc_matches_decompressed_block_stream": crc_matches,
            "catalog_crc_matches_compressed_file_bytes": raw_crc_matches,
        },
        "status": "PASS" if size_matches and crc_matches else "CATALOG_MISMATCH",
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Read-only Addressables v2 catalog and UnityFS CRC/size audit."
    )
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--bundle-root", required=True, type=Path)
    parser.add_argument("--bundle-name", action="append", default=[])
    parser.add_argument("--manifest", action="append", type=Path, default=[])
    parser.add_argument("--bundle-list", action="append", type=Path, default=[])
    parser.add_argument("--require-match", action="store_true")
    args = parser.parse_args()

    try:
        catalog_path = args.catalog.resolve()
        catalog = catalog_path.read_bytes()
        header = parse_catalog_header(catalog)
        names = list(args.bundle_name)
        for manifest in args.manifest:
            names.extend(names_from_manifest(manifest))
        for bundle_list in args.bundle_list:
            names.extend(
                line.strip()
                for line in bundle_list.read_text(encoding="utf-8-sig").splitlines()
                if line.strip() and not line.lstrip().startswith("#")
            )
        names = sorted({PurePosixPath(name.replace("\\", "/")).name for name in names})
        if not names:
            raise AuditError("provide at least one --bundle-name, --manifest, or --bundle-list")

        entries = [audit_bundle(catalog, args.bundle_root, name) for name in names]
        mismatches = [entry["bundle_name"] for entry in entries if entry["status"] != "PASS"]
        report = {
            "catalog_path": str(catalog_path),
            "catalog_size": len(catalog),
            "catalog_header": header,
            "crc_semantics_tested": "zlib CRC-32 of the concatenated decompressed UnityFS data-block stream",
            "bundle_count": len(entries),
            "status": "PASS" if not mismatches else "CATALOG_MISMATCH",
            "mismatches": mismatches,
            "bundles": entries,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if args.require_match and mismatches else 0
    except (AuditError, OSError, ValueError, json.JSONDecodeError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
