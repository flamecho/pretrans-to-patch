"""File-relative COPY/ZLIB extension of the accepted PSP template runtime.

Growth is appended after the actual input end; owned directory fields are
redirected. Unchanged resource bytes and arbitrary original tails are retained.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import zipfile
import zlib

from iso_files import ISOImage, canonical, BLOCK, SECTOR

ASSET_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
CONFIG = json.loads((ASSET_ROOT / "patcher_config.json").read_text("utf-8"))
TITLE, DISC_ID = CONFIG["title"], CONFIG["disc_id"]
FORMAT = "PSP_ISO_FILE_COPY_ZLIB_V2"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_payload(path=None):
    selected = Path(path or ASSET_ROOT / "payload.zip")
    with selected.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == CONFIG["payload_sha256"], "补丁数据身份不匹配。")
    with zipfile.ZipFile(selected) as archive:
        require(archive.testzip() is None, "补丁内容校验失败。")
        names = archive.namelist()
        require(len(names) == len(set(names)), "补丁内存在重复项目。")
        manifest = json.loads(archive.read("manifest.json"))
        require(manifest["format"] == FORMAT and manifest["disc_id"] == DISC_ID, "补丁格式或游戏身份不匹配。")
        files = {r["path"]: r for r in manifest["files"]}
        require(len(files) == len(manifest["files"]) and files, "补丁文件清单无效。")
        expected, segments = {"manifest.json"}, []
        for path, row in files.items():
            require(canonical(path) == path and type(row["source_size"]) is int and type(row["target_size"]) is int
                    and 0 <= row["source_size"] <= 0xffffffff and 0 <= row["target_size"] <= 0xffffffff, "补丁文件路径或长度无效。")
            operations = row.get("operations")
            changed = row["source_size"] != row["target_size"] or row["source_sha256"] != row["target_sha256"]
            require((operations is not None) == changed, "补丁变更清单不一致。")
            if not changed:
                continue
            done = 0
            for operation in operations:
                length = operation["size"]
                require(type(length) is int and 0 < length <= row["target_size"], "补丁操作长度无效。")
                if operation["kind"] == "copy":
                    offset = operation["offset"]
                    require(type(offset) is int and 0 <= offset and offset + length <= row["source_size"], "补丁复制范围无效。")
                elif operation["kind"] == "data":
                    require(length <= BLOCK and operation["payload"] not in expected, "补丁数据范围无效。")
                    expected.add(operation["payload"])
                    compressed = archive.read(operation["payload"])
                    require(sha(compressed) == operation["compressed_sha256"], "压缩补丁数据校验失败。")
                    decoder = zlib.decompressobj()
                    value = decoder.decompress(compressed, length + 1)
                    require(len(value) == length and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
                            and sha(value) == operation["sha256"], "补丁数据校验失败。")
                    segments.append(operation)
                else:
                    raise ValueError("补丁包含未知的操作。")
                done += length
            require(done == row["target_size"], "补丁目标文件长度不一致。")
        require(set(names) == expected, "补丁项目清单不一致。")
    return manifest, segments


def validate_files(iso, manifest, target=False, progress=lambda p, text: None):
    expected = {r["path"]: r for r in manifest["files"]}
    missing, extra = set(expected) - set(iso.files), set(iso.files) - set(expected)
    if missing or extra:
        detail = ("缺少：" + "、".join(sorted(missing))) if missing else ("多出：" + "、".join(sorted(extra)))
        raise ValueError("ISO 内部文件清单不匹配。" + detail)
    size_key, hash_key = ("target_size", "target_sha256") if target else ("source_size", "source_sha256")
    unique, seen = [], set()
    for path, info in expected.items():
        for entry in iso.aliases[path]:
            require(entry["size"] == info[size_key], "ISO 内部文件大小不匹配：" + path)
            marker = (path, tuple((s["physical"], s["size"]) for s in entry["spans"]))
            if marker not in seen:
                seen.add(marker)
                unique.append((path, entry))
    total, done, results = sum(e["size"] for _, e in unique), 0, []

    def tick(size):
        nonlocal done
        done += size
        progress(done / total if total else 1, "正在核对内部游戏文件……")

    for path, entry in unique:
        digest = iso.digest_entry(entry, tick)
        require(digest == expected[path][hash_key], ("汉化文件校验失败：" if target else "ISO 内部文件内容不匹配：") + path)
        results.append({"path": path, "view": entry["view"], "size": entry["size"], "sha256": digest, "spans": entry["spans"]})
    return results


def inspect_source(source, payload=None):
    manifest, _ = read_payload(payload)
    with ISOImage(source) as iso:
        files = validate_files(iso, manifest)
        return {"status": "PASS_INTERNAL_FILES", "iso_size": iso.size, "files_checked": len(iso.files),
                "physical_copies_checked": len(files), "views": list(iso.views), "files": files,
                "compatibility": "All internal paths, sizes and complete SHA256; ISO size/hash/padding/timestamps/LBAs are not identity checks"}


def merge_ranges(ranges):
    result = []
    for a, b in sorted(ranges):
        require(0 <= a <= b, "写入范围无效。")
        if result and a <= result[-1][1]:
            result[-1] = (result[-1][0], max(b, result[-1][1]))
        elif a != b:
            result.append((a, b))
    return result


def recipe_blocks(original, path, row, archive):
    for operation in row["operations"]:
        if operation["kind"] == "copy":
            start, remaining = operation["offset"], operation["size"]
            while remaining:
                length = min(remaining, BLOCK)
                yield original.read(path, start, length)
                start += length
                remaining -= length
        else:
            value = zlib.decompress(archive.read(operation["payload"]))
            require(len(value) == operation["size"] and sha(value) == operation["sha256"], "补丁数据校验失败。")
            yield value


def transform(source, target, report=lambda value, text: None, payload=None):
    source, target = Path(source).resolve(), Path(target).resolve()
    require(source != target, "原版与输出文件必须使用不同路径。")
    if target.exists():
        raise FileExistsError("输出文件已经存在，请另选一个新文件名。")
    partial = target.with_name(target.name + ".partial")
    if partial.exists():
        raise FileExistsError("未完成文件已经存在，请先检查或另选输出文件名。")
    manifest, _ = read_payload(payload)
    initial_stat = source.stat()
    with ISOImage(source) as original:
        validated = validate_files(original, manifest, progress=lambda p, s: report(p * 20, s))
        changed = [r for r in manifest["files"] if "operations" in r]
        relocations, append_at = {}, (original.size + SECTOR - 1) // SECTOR * SECTOR
        for row in changed:
            if row["source_size"] != row["target_size"]:
                for entry in original.aliases[row["path"]]:
                    prefix = sum(c["size"] for c in entry["records"][:-1])
                    require(prefix <= row["target_size"], "目标大小不足以保留该镜像的多段结构。")
                relocations[row["path"]] = append_at
                append_at = (append_at + row["target_size"] + SECTOR - 1) // SECTOR * SECTOR
        output_size = append_at if relocations else original.size
        require(shutil.disk_usage(target.parent).free >= output_size + (16 << 20), "输出位置的可用空间不足。")
        original.stream.seek(0)
        with partial.open("xb") as output:
            done = 0
            for block in iter(lambda: original.stream.read(BLOCK), b""):
                output.write(block)
                done += len(block)
                report(20 + 25 * done / original.size, "正在复制当前镜像……")
            output.truncate(output_size)
            output.flush()
        writes, metadata_writes = [], []
        with partial.open("r+b") as output, zipfile.ZipFile(payload or ASSET_ROOT / "payload.zip") as archive:

            def put(at, data, metadata=False):
                output.seek(at)
                require(output.write(data) == len(data), "写入汉化文件失败。")
                (metadata_writes if metadata else writes).append((at, at + len(data)))

            for index, row in enumerate(changed):
                path, logical, digest = row["path"], 0, hashlib.sha256()
                aliases, seen = [], set()
                for entry in original.aliases[path]:
                    marker = tuple((s["physical"], s["size"]) for s in entry["spans"])
                    if marker not in seen:
                        seen.add(marker)
                        aliases.append(entry)
                for value in recipe_blocks(original, path, row, archive):
                    digest.update(value)
                    if path in relocations:
                        put(relocations[path] + logical, value)
                    else:
                        old = original.read(path, logical, len(value))
                        if old != value:
                            left = next(i for i, (a, b) in enumerate(zip(old, value)) if a != b)
                            right = len(value) - next(i for i, (a, b) in enumerate(zip(reversed(old), reversed(value))) if a != b)
                            for entry in aliases:
                                cursor = left
                                for physical, length in original.entry_slices(entry, logical + left, right - left):
                                    put(physical, value[cursor:cursor + length])
                                    cursor += length
                    logical += len(value)
                    report(45 + 25 * (index + logical / max(row["target_size"], 1)) / len(changed), "正在按当前目录写入汉化资源……")
                require(logical == row["target_size"] and digest.hexdigest() == row["target_sha256"], "汉化资源重建校验失败：" + path)
                if path in relocations:
                    updated = set()
                    for entry in original.aliases[path]:
                        offset = 0
                        for i, record in enumerate(entry["records"]):
                            length = record["size"] if i + 1 < len(entry["records"]) else row["target_size"] - offset
                            at = record["record_at"]
                            require(offset % SECTOR == 0 and 0 <= length <= 0xffffffff, "重定位文件的分段长度无效。")
                            new_lba = (relocations[path] + offset) // SECTOR
                            edits = [(at + 1, b"\0"), (at + 2, struct.pack("<I", new_lba) + struct.pack(">I", new_lba)),
                                     (at + 10, struct.pack("<I", length) + struct.pack(">I", length)), (at + 26, b"\0\0")]
                            for position, data in edits:
                                if (position, data) not in updated:
                                    put(position, data, True)
                                    updated.add((position, data))
                            offset += length
                        require(offset == row["target_size"], "重定位后的文件长度无效。")
            if relocations:
                volume_blocks = output_size // SECTOR
                for descriptor in original.descriptors:
                    put(descriptor + 80, struct.pack("<I", volume_blocks) + struct.pack(">I", volume_blocks), True)
            output.flush()
            os.fsync(output.fileno())
        with ISOImage(partial) as patched:
            require(set(patched.views) == set(original.views), "输出镜像的目录视图发生变化。")
            validate_files(patched, manifest, target=True, progress=lambda p, s: report(70 + 15 * p, "正在核对汉化后的全部内部文件……"))
            for row in manifest["files"]:
                if row["path"] not in relocations:
                    for before, after in zip(original.aliases[row["path"]], patched.aliases[row["path"]]):
                        require(before["spans"] == after["spans"], "非增长资源的文件位置发生变化。")
        allowed = merge_ranges(writes + metadata_writes)
        input_digest, output_digest, outside, cursor = hashlib.sha256(), hashlib.sha256(), 0, 0
        original.stream.seek(0)
        with partial.open("rb") as output:
            while cursor < original.size:
                a = original.stream.read(min(BLOCK, original.size - cursor))
                b = output.read(len(a))
                require(a and len(a) == len(b), "输出镜像不完整。")
                input_digest.update(a)
                output_digest.update(b)
                left = 0
                for start, end in allowed:
                    lo, hi = max(cursor, start), min(cursor + len(a), end)
                    if lo < hi:
                        require(a[left:lo - cursor] == b[left:lo - cursor], "许可写入范围以外的数据发生变化。")
                        outside += lo - cursor - left
                        left = hi - cursor
                require(a[left:] == b[left:], "许可写入范围以外的数据发生变化。")
                outside += len(a) - left
                cursor += len(a)
                report(85 + 15 * cursor / original.size, "正在核对原始尾部、目录与未改动数据……")
            for block in iter(lambda: output.read(BLOCK), b""):
                output_digest.update(block)
        final_stat = source.stat()
        require((initial_stat.st_size, initial_stat.st_mtime_ns, initial_stat.st_ino) ==
                (final_stat.st_size, final_stat.st_mtime_ns, final_stat.st_ino), "处理期间原版文件发生变化。")
        require(partial.stat().st_size == output_size and not target.exists(), "输出路径或大小发生变化。")
        os.rename(partial, target)
        report(100, "制作完成，内部文件和未改动数据均通过校验。")
        return {"output": str(target), "size": output_size, "sha256": output_digest.hexdigest(),
                "input_sha256_informational_only": input_digest.hexdigest(), "source_modified": False,
                "verified_internal_files": len(original.files), "physical_copies_checked": len(validated),
                "write_ranges": [{"offset": a, "size": b - a} for a, b in allowed],
                "metadata_write_ranges": [{"offset": a, "size": b - a} for a, b in merge_ranges(metadata_writes)],
                "relocated_files": [{"path": p, "offset": at} for p, at in relocations.items()],
                "outside_write_ranges_unchanged_bytes": outside, "original_bytes_preserved_outside_owned_ranges": True,
                "original_tail_preserved": True, "whole_iso_hash_used_for_compatibility": False,
                "runtime_tested": False}
