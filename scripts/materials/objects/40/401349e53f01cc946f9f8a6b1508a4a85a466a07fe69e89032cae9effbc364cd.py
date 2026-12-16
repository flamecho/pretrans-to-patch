from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import struct
from pathlib import Path


ROOT = Path(r"INPUT_PATH")
SOURCE = Path(r"INPUT_PATH]クロノスタシア.iso")
PATCH_ROOT = ROOT / "build_eboot_ready"
OUTPUT = ROOT / "startup_matrix_20261202" / (
    "F_original_eboot_translated_resources_original_record_lengths.iso"
)
REPORT = OUTPUT.with_suffix(".json")
BLOCK = 2048
COPY_BLOCK = 8 * 1024 * 1024

ORIGINAL_SHA256 = {
    "/PSP_GAME/SYSDIR/EBOOT.BIN": "b7e0dce0f1bf4cc7c0c13c6dfd15f0aed86a184fdf81849a4c3be97399768b79",
    "/PSP_GAME/USRDIR/MES.DAT": "4a7145de4a99665c51733cff42a7cdb94b35c74b199bb55847d4a2a9f16cbfe3",
    "/PSP_GAME/USRDIR/RES.DAT": "cb20d40b7e6af0c0391286486a75d8bcfbcdf6364d0b0c3b03565ba641843fbd",
}
PATCH_SHA256 = {
    "/PSP_GAME/USRDIR/MES.DAT": "8bbb710cf2eea27c8c36e8443a9113e3b969bb0b4d76d77d0fc0779380a674a1",
    "/PSP_GAME/USRDIR/RES.DAT": "38422326b4105f294d1a419fad0174123c2031fb8c4de4cf294a1584fda57322",
}
PATCH_LOCAL = {
    "/PSP_GAME/USRDIR/MES.DAT": PATCH_ROOT / "MES.DAT",
    "/PSP_GAME/USRDIR/RES.DAT": PATCH_ROOT / "RES.DAT",
}
PROTECTED_PATHS = (
    "/PSP_GAME/SYSDIR/BOOT.BIN",
    "/PSP_GAME/USRDIR/MOVIE.DAT",
    "/UMD_DATA.BIN",
)


def paired_u32(data: bytes, offset: int, label: str) -> int:
    little = struct.unpack_from("<I", data, offset)[0]
    big = struct.unpack_from(">I", data, offset + 4)[0]
    if little != big:
        raise ValueError(f"{label} 的 ISO 双端序字段不一致。")
    return little


def parse_directory_record(record: bytes) -> dict[str, int | bytes]:
    if len(record) < 34 or record[0] != len(record):
        raise ValueError("ISO 目录记录长度无效。")
    identifier_length = record[32]
    identifier_end = 33 + identifier_length
    if identifier_end > len(record):
        raise ValueError("ISO 文件名超出目录记录边界。")
    return {
        "lba": paired_u32(record, 2, "文件扇区地址"),
        "length": paired_u32(record, 10, "文件长度"),
        "flags": record[25],
        "identifier": record[33:identifier_end],
    }


class Iso9660:
    def __init__(self, path: Path):
        self.path = path
        self.stream = path.open("rb")
        self.size = path.stat().st_size
        self.block_size = BLOCK
        self.volume_space_size = 0
        self.records: dict[str, dict[str, int]] = {}
        self._read_primary_volume_descriptor()
        self._walk_directory("", self.root_lba, self.root_length, set())

    def close(self) -> None:
        self.stream.close()

    def _read_primary_volume_descriptor(self) -> None:
        self.stream.seek(16 * BLOCK)
        pvd = None
        for sector_index in range(16, 64):
            sector = self.stream.read(BLOCK)
            if len(sector) != BLOCK:
                break
            if sector[1:6] != b"CD001" or sector[6] != 1:
                raise ValueError("ISO 卷描述符标记无效。")
            if sector[0] == 1:
                pvd = sector
                break
            if sector[0] == 255:
                break
        if pvd is None:
            raise ValueError("未找到 ISO9660 主卷描述符。")

        little_block = struct.unpack_from("<H", pvd, 128)[0]
        big_block = struct.unpack_from(">H", pvd, 130)[0]
        if little_block != big_block or little_block != BLOCK:
            raise ValueError("ISO 逻辑扇区大小不正确。")
        self.volume_space_size = paired_u32(pvd, 80, "卷扇区总数")
        if self.size != self.volume_space_size * BLOCK:
            raise ValueError("ISO 文件大小与卷扇区总数不符。")

        root_length = pvd[156]
        root_record = parse_directory_record(pvd[156 : 156 + root_length])
        if not (root_record["flags"] & 0x02):
            raise ValueError("ISO 根目录记录没有目录标记。")
        self.root_lba = int(root_record["lba"])
        self.root_length = int(root_record["length"])

    def _read_extent(self, lba: int, length: int) -> bytes:
        start = lba * self.block_size
        end = start + length
        if start < 0 or end > self.size:
            raise ValueError(f"ISO 文件区超出镜像边界：LBA {lba}, 长度 {length}")
        self.stream.seek(start)
        data = self.stream.read(length)
        if len(data) != length:
            raise ValueError("ISO 文件区读取不完整。")
        return data

    def _walk_directory(
        self,
        parent: str,
        lba: int,
        length: int,
        visited: set[tuple[int, int]],
    ) -> None:
        marker = (lba, length)
        if marker in visited:
            raise ValueError(f"ISO 目录出现循环引用：{marker}")
        visited.add(marker)
        data = self._read_extent(lba, length)
        cursor = 0
        while cursor < len(data):
            record_length = data[cursor]
            if record_length == 0:
                cursor = ((cursor // self.block_size) + 1) * self.block_size
                continue
            if cursor + record_length > len(data):
                raise ValueError("ISO 目录记录超出目录数据边界。")
            parsed = parse_directory_record(data[cursor : cursor + record_length])
            cursor += record_length
            identifier = bytes(parsed["identifier"])
            if identifier in (b"\x00", b"\x01"):
                continue
            name = identifier.decode("ascii").split(";", 1)[0].rstrip(".")
            path = f"{parent}/{name}" if parent else f"/{name}"
            normalized = {
                "lba": int(parsed["lba"]),
                "length": int(parsed["length"]),
                "flags": int(parsed["flags"]),
            }
            if path in self.records:
                raise ValueError(f"ISO 中存在重复路径：{path}")
            self.records[path] = normalized
            if normalized["flags"] & 0x02:
                self._walk_directory(
                    path,
                    normalized["lba"],
                    normalized["length"],
                    visited,
                )

    def member_info(self, path: str) -> dict[str, int]:
        try:
            record = self.records[path.upper()]
        except KeyError as error:
            raise FileNotFoundError(f"ISO 中找不到文件：{path}") from error
        if record["flags"] & 0x80:
            raise ValueError(f"目标文件采用多段 extent，当前脚本不支持：{path}")
        return record

    def hash_member(self, path: str) -> str:
        record = self.member_info(path)
        digest = hashlib.sha256()
        start = record["lba"] * self.block_size
        remaining = record["length"]
        self.stream.seek(start)
        while remaining:
            block = self.stream.read(min(COPY_BLOCK, remaining))
            if not block:
                raise ValueError(f"ISO 文件读取不完整：{path}")
            digest.update(block)
            remaining -= len(block)
        return digest.hexdigest()

    def read_member_prefix(self, path: str, length: int) -> bytes:
        record = self.member_info(path)
        if length > record["length"]:
            raise ValueError(f"读取长度超过 ISO 文件长度：{path}")
        self.stream.seek(record["lba"] * self.block_size)
        data = self.stream.read(length)
        if len(data) != length:
            raise ValueError(f"ISO 文件读取不完整：{path}")
        return data


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(COPY_BLOCK), b""):
            digest.update(block)
    return digest.hexdigest()


def compare_equal_span(source_stream, output_stream, start: int, length: int) -> None:
    source_stream.seek(start)
    output_stream.seek(start)
    remaining = length
    position = start
    while remaining:
        size = min(COPY_BLOCK, remaining)
        source_bytes = source_stream.read(size)
        output_bytes = output_stream.read(size)
        if source_bytes != output_bytes:
            mismatch = next(
                index
                for index, (left, right) in enumerate(zip(source_bytes, output_bytes))
                if left != right
            )
            raise AssertionError(
                f"ISO 在允许写入范围外发生变化，偏移 0x{position + mismatch:X}"
            )
        position += size
        remaining -= size


def count_differences(source_stream, output_stream, start: int, length: int) -> int:
    source_stream.seek(start)
    output_stream.seek(start)
    remaining = length
    differences = 0
    while remaining:
        size = min(COPY_BLOCK, remaining)
        left = source_stream.read(size)
        right = output_stream.read(size)
        differences += sum(a != b for a, b in zip(left, right))
        remaining -= size
    return differences


def main() -> None:
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    if OUTPUT.exists() or REPORT.exists():
        raise FileExistsError("隔离测试输出已存在，拒绝覆盖。")

    for iso_path, local in PATCH_LOCAL.items():
        patch_hash = sha256_file(local)
        if patch_hash != PATCH_SHA256[iso_path]:
            raise AssertionError(
                f"汉化文件哈希不符：{local}\n预期 {PATCH_SHA256[iso_path]}\n实际 {patch_hash}"
            )

    source_iso = Iso9660(SOURCE)
    try:
        source_size = source_iso.size
        original_records = {
            path: source_iso.member_info(path)
            for path in (*ORIGINAL_SHA256.keys(), *PROTECTED_PATHS)
        }
        original_hashes = {
            path: source_iso.hash_member(path)
            for path in ORIGINAL_SHA256
        }
        for path, expected in ORIGINAL_SHA256.items():
            if original_hashes[path] != expected:
                raise AssertionError(
                    f"原版文件哈希不符：{path}\n预期 {expected}\n实际 {original_hashes[path]}"
                )

        patch_info = {}
        for path, local in PATCH_LOCAL.items():
            record = original_records[path]
            patch_length = local.stat().st_size
            capacity = math.ceil(record["length"] / BLOCK) * BLOCK
            if patch_length > record["length"] or patch_length > capacity:
                raise AssertionError(
                    f"{path} 的汉化版超出原始文件长度或分配扇区容量。"
                )
            patch_info[path] = {
                "lba": record["lba"],
                "recorded_length": record["length"],
                "allocated_capacity": capacity,
                "patch_length": patch_length,
                "patch_sha256": PATCH_SHA256[path],
            }
        pvd_info = {
            "logical_block_size": BLOCK,
            "volume_space_size": source_iso.volume_space_size,
        }
    finally:
        source_iso.close()

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SOURCE, OUTPUT)
    with OUTPUT.open("r+b") as output_stream:
        for iso_path, local in PATCH_LOCAL.items():
            destination_offset = patch_info[iso_path]["lba"] * BLOCK
            output_stream.seek(destination_offset)
            with local.open("rb") as patch_stream:
                shutil.copyfileobj(patch_stream, output_stream, COPY_BLOCK)
        output_stream.flush()
        os.fsync(output_stream.fileno())

    if OUTPUT.stat().st_size != source_size:
        raise AssertionError("输出 ISO 大小改变。")

    check_iso = Iso9660(OUTPUT)
    try:
        if check_iso.volume_space_size != pvd_info["volume_space_size"]:
            raise AssertionError("输出 ISO 的卷大小改变。")
        for path, expected_record in original_records.items():
            if check_iso.member_info(path) != expected_record:
                raise AssertionError(f"ISO 目录记录改变：{path}")

        patched_prefix_hashes = {}
        full_member_hashes = {}
        for path, info in patch_info.items():
            prefix = check_iso.read_member_prefix(path, info["patch_length"])
            patched_prefix_hashes[path] = hashlib.sha256(prefix).hexdigest()
            if patched_prefix_hashes[path] != PATCH_SHA256[path]:
                raise AssertionError(f"汉化文件写入回读失败：{path}")
            full_member_hashes[path] = check_iso.hash_member(path)

        protected_hashes = {
            path: check_iso.hash_member(path)
            for path in PROTECTED_PATHS
        }
        for path in PROTECTED_PATHS:
            if protected_hashes[path] != sha256_member_from_path(SOURCE, path):
                raise AssertionError(f"保护文件内容改变：{path}")
    finally:
        check_iso.close()

    allowed_spans = sorted(
        (
            patch_info[path]["lba"] * BLOCK,
            patch_info[path]["lba"] * BLOCK + patch_info[path]["patch_length"],
            path,
        )
        for path in PATCH_LOCAL
    )
    for previous, current in zip(allowed_spans, allowed_spans[1:]):
        if previous[1] > current[0]:
            raise AssertionError(f"ISO 文件数据区重叠：{previous[2]} / {current[2]}")
    changed_counts = {}
    with SOURCE.open("rb") as source_stream, OUTPUT.open("rb") as output_stream:
        cursor = 0
        for start, end, path in allowed_spans:
            compare_equal_span(source_stream, output_stream, cursor, start - cursor)
            changed_counts[path] = count_differences(
                source_stream, output_stream, start, end - start
            )
            cursor = end
        compare_equal_span(source_stream, output_stream, cursor, source_size - cursor)

    report = {
        "purpose": "隔离测试：保留原 ISO 文件记录长度和原始 LBA，只替换汉化 MES/RES 的文件内容前缀。",
        "source_iso": str(SOURCE),
        "source_iso_size": source_size,
        "source_iso_sha256": sha256_file(SOURCE),
        "output_iso": str(OUTPUT),
        "output_iso_size": OUTPUT.stat().st_size,
        "output_iso_sha256": sha256_file(OUTPUT),
        "pvd": pvd_info,
        "original_hashes": original_hashes,
        "patches": patch_info,
        "verified_patch_prefix_sha256": patched_prefix_hashes,
        "full_member_sha256_after_patch_and_original_tail": full_member_hashes,
        "protected_members": {
            path: {
                **original_records[path],
                "sha256": protected_hashes[path],
            }
            for path in PROTECTED_PATHS
        },
        "changed_byte_counts_inside_patch_prefixes": changed_counts,
        "outside_patch_prefixes_identical": True,
        "runtime_tested": False,
    }
    REPORT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


def sha256_member_from_path(iso_path: Path, member_path: str) -> str:
    iso = Iso9660(iso_path)
    try:
        return iso.hash_member(member_path)
    finally:
        iso.close()


if __name__ == "__main__":
    main()
