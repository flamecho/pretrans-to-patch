"""Read ISO9660 file contents and map logical offsets to this image's extents."""
from pathlib import Path
import hashlib
import re
import struct

SECTOR = 2048
BLOCK = 8 << 20


def canonical(path):
    parts = path.replace("\\", "/").strip("/").split("/")
    if not parts or any(not p or p in (".", "..") for p in parts):
        raise ValueError("ISO 文件路径无效。")
    return "/" + "/".join(re.sub(r";[0-9]+$", "", p).upper() for p in parts)


def both(data, offset, width):
    a = int.from_bytes(data[offset:offset + width], "little")
    b = int.from_bytes(data[offset + width:offset + width * 2], "big")
    if a != b:
        raise ValueError("ISO 目录的双字节序数值不一致。")
    return a


class ISOImage:
    def __init__(self, path):
        self.path = Path(path)
        self.stream = self.path.open("rb")
        self.size = self.path.stat().st_size
        self.files = {}
        self.metadata = []
        try:
            self._scan()
        except Exception:
            self.close()
            raise

    def close(self):
        self.stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def _read(self, offset, size):
        if offset < 0 or size < 0 or offset + size > self.size:
            raise ValueError("ISO 文件范围越界或镜像不完整。")
        self.stream.seek(offset)
        data = self.stream.read(size)
        if len(data) != size:
            raise ValueError("读取 ISO 失败。")
        return data

    @staticmethod
    def _record(raw):
        if len(raw) < 34 or raw[0] != len(raw) or 33 + raw[32] > len(raw):
            raise ValueError("ISO 目录记录不完整。")
        volume = both(raw, 28, 2)
        if volume != 1:
            raise ValueError("不支持跨多张光盘的文件记录。")
        return {"lba": both(raw, 2, 4), "size": both(raw, 10, 4),
                "attributes": raw[1], "flags": raw[25], "unit": raw[26], "gap": raw[27],
                "name": raw[33:33 + raw[32]]}

    def _spans(self, chunks):
        spans = []
        logical = 0
        for chunk in chunks:
            left = chunk["size"]
            physical = (chunk["lba"] + chunk["attributes"]) * SECTOR
            if chunk["attributes"]:
                self.metadata.append((chunk["lba"] * SECTOR, physical))
            unit = chunk["unit"] * SECTOR
            if not unit and chunk["gap"]:
                raise ValueError("ISO 交错存储参数无效。")
            while left:
                size = min(left, unit) if unit else left
                if physical < 0 or physical + size > self.size:
                    raise ValueError("ISO 内部文件超出镜像边界。")
                spans.append({"logical": logical, "physical": physical, "size": size})
                logical += size
                left -= size
                physical += size + chunk["gap"] * SECTOR
        return spans

    def _scan(self):
        primary = None
        for sector in range(16, 272):
            block = self._read(sector * SECTOR, SECTOR)
            kind = block[0]
            versions = (1, 2) if kind == 2 else (1,)
            if block[1:6] != b"CD001" or block[6] not in versions:
                raise ValueError("不是有效的 ISO9660 镜像。")
            if kind in (1, 2):
                if both(block, 128, 2) != SECTOR:
                    raise ValueError("该镜像不是 PSP 使用的 2048 字节扇区格式。")
                table_size = both(block, 132, 4)
                for offset, endian in ((140, "little"), (144, "little"), (148, "big"), (152, "big")):
                    lba = int.from_bytes(block[offset:offset + 4], endian)
                    if lba:
                        self._read(lba * SECTOR, table_size)
                        self.metadata.append((lba * SECTOR, lba * SECTOR + table_size))
                if kind == 1:
                    if primary is not None:
                        raise ValueError("ISO 包含多个主卷目录。")
                    primary = block
            if kind == 255:
                self.metadata.append((0, (sector + 1) * SECTOR))
                break
        else:
            raise ValueError("ISO 卷描述符没有结束标记。")
        if primary is None:
            raise ValueError("ISO 缺少主卷目录。")
        root = self._record(primary[156:156 + primary[156]])
        queue, seen = [("", root)], set()
        node_count = 0
        while queue:
            parent, directory = queue.pop()
            if not directory["flags"] & 2 or directory["flags"] & 128:
                raise ValueError("ISO 目录类型无效。")
            marker = (directory["lba"], directory["size"], directory["attributes"])
            if marker in seen:
                raise ValueError("ISO 目录循环或重复引用。")
            seen.add(marker)
            if directory["size"] > 32 << 20:
                raise ValueError("ISO 单个目录异常大。")
            spans = self._spans([directory])
            data = b"".join(self._read(s["physical"], s["size"]) for s in spans)
            self.metadata.extend((s["physical"], s["physical"] + s["size"]) for s in spans)
            position, pending = 0, None
            while position < len(data):
                length = data[position]
                if not length:
                    position = (position // SECTOR + 1) * SECTOR
                    continue
                if position + length > len(data) or position % SECTOR + length > SECTOR:
                    raise ValueError("ISO 目录记录越过扇区边界。")
                item = self._record(data[position:position + length])
                position += length
                if item["name"] in (b"\0", b"\1"):
                    continue
                node_count += 1
                if node_count > 100000:
                    raise ValueError("ISO 目录项目异常多。")
                try:
                    name = item["name"].decode("ascii")
                except UnicodeDecodeError as exc:
                    raise ValueError("ISO 主目录含无法识别的文件名。") from exc
                if "/" in name or "\\" in name or name in (".", ".."):
                    raise ValueError("ISO 文件名无效。")
                path = parent + "/" + name
                if item["flags"] & 2:
                    if pending:
                        raise ValueError("ISO 多段文件记录中断。")
                    queue.append((path, item))
                    continue
                if pending is not None:
                    if item["name"] != pending["name"]:
                        raise ValueError("ISO 多段文件名不一致。")
                    pending["chunks"].append(item)
                else:
                    pending = {"name": item["name"], "path": path, "chunks": [item]}
                if not item["flags"] & 128:
                    key = canonical(pending["path"])
                    if key in self.files:
                        raise ValueError("ISO 包含重名或大小写冲突的文件：" + key)
                    parts = self._spans(pending["chunks"])
                    self.files[key] = {"path": key, "actual_path": pending["path"],
                                       "size": sum(c["size"] for c in pending["chunks"]), "spans": parts}
                    pending = None
            if pending:
                raise ValueError("ISO 多段文件没有结束记录。")
        ranges = sorted((s["physical"], s["physical"] + s["size"], path)
                        for path, file in self.files.items() for s in file["spans"])
        for a, b in zip(ranges, ranges[1:]):
            if a[1] > b[0]:
                raise ValueError("ISO 内部文件的存储范围重叠。")
        for start, end, path in ranges:
            if any(start < b and a < end for a, b in self.metadata):
                raise ValueError("ISO 文件与目录元数据重叠：" + path)

    def slices(self, path, offset=0, size=None):
        file = self.files[canonical(path)]
        size = file["size"] - offset if size is None else size
        if offset < 0 or size < 0 or offset + size > file["size"]:
            raise ValueError("文件内差分范围越界：" + path)
        end, done = offset + size, 0
        for span in file["spans"]:
            a, b = max(offset, span["logical"]), min(end, span["logical"] + span["size"])
            if a < b:
                yield span["physical"] + a - span["logical"], b - a
                done += b - a
        if done != size:
            raise ValueError("ISO 文件分段不完整：" + path)

    def read(self, path, offset, size, stream=None):
        stream = stream or self.stream
        data = bytearray()
        for physical, length in self.slices(path, offset, size):
            stream.seek(physical)
            chunk = stream.read(length)
            if len(chunk) != length:
                raise ValueError("读取内部文件失败：" + path)
            data.extend(chunk)
        return bytes(data)

    def digest(self, path, progress=lambda size: None):
        digest = hashlib.sha256()
        for physical, length in self.slices(path):
            self.stream.seek(physical)
            while length:
                chunk = self.stream.read(min(length, BLOCK))
                if not chunk:
                    raise ValueError("内部文件被截断：" + path)
                digest.update(chunk)
                length -= len(chunk)
                progress(len(chunk))
        return digest.hexdigest()
