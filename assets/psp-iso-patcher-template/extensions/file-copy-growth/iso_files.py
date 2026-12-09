"""PSP template ISO reader extended for current-directory aliases and growth."""
import hashlib
from pathlib import Path
import re

SECTOR = 2048
BLOCK = 8 << 20


def canonical(path):
    parts = path.replace("\\", "/").strip("/").split("/")
    if not parts or any(not p or p in (".", "..") for p in parts):
        raise ValueError("ISO 文件路径无效。")
    return "/" + "/".join(re.sub(r";[0-9]+$", "", p).upper() for p in parts)


def both(data, offset, width):
    if offset < 0 or offset + width * 2 > len(data):
        raise ValueError("ISO 双字节序字段不完整。")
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
        self.files, self.views, self.aliases = {}, {}, {}
        self.metadata, self.descriptors = [], []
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
    def _record(raw, at):
        if len(raw) < 34 or raw[0] != len(raw) or 33 + raw[32] > len(raw):
            raise ValueError("ISO 目录记录不完整。")
        if both(raw, 28, 2) != 1:
            raise ValueError("不支持跨多张光盘的文件记录。")
        return {"lba": both(raw, 2, 4), "size": both(raw, 10, 4), "attributes": raw[1],
                "flags": raw[25], "unit": raw[26], "gap": raw[27],
                "name": raw[33:33 + raw[32]], "record_at": at}

    def _spans(self, chunks):
        spans, logical = [], 0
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

    @staticmethod
    def entry_slices(file, offset=0, size=None):
        size = file["size"] - offset if size is None else size
        if offset < 0 or size < 0 or offset + size > file["size"]:
            raise ValueError("文件内差分范围越界：" + file["path"])
        end, done = offset + size, 0
        for span in file["spans"]:
            a, b = max(offset, span["logical"]), min(end, span["logical"] + span["size"])
            if a < b:
                yield span["physical"] + a - span["logical"], b - a
                done += b - a
        if done != size:
            raise ValueError("ISO 文件分段不完整：" + file["path"])

    def _walk(self, root, view, joliet):
        files, queue, seen, node_count = {}, [("", root)], set(), 0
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
            directory_info = {"path": parent, "size": directory["size"], "spans": spans}
            data = self.read_entry(directory_info, 0, directory["size"])
            self.metadata.extend((s["physical"], s["physical"] + s["size"]) for s in spans)
            position, pending = 0, None
            while position < len(data):
                length = data[position]
                if not length:
                    position = (position // SECTOR + 1) * SECTOR
                    continue
                if position + length > len(data) or position % SECTOR + length > SECTOR:
                    raise ValueError("ISO 目录记录越过扇区边界。")
                physical = list(self.entry_slices(directory_info, position, length))
                if len(physical) != 1:
                    raise ValueError("ISO 目录记录的物理位置不连续。")
                item = self._record(data[position:position + length], physical[0][0])
                position += length
                if item["name"] in (b"\0", b"\1"):
                    continue
                node_count += 1
                if node_count > 100000:
                    raise ValueError("ISO 目录项目异常多。")
                try:
                    name = item["name"].decode("utf-16-be" if joliet else "ascii")
                except UnicodeDecodeError as exc:
                    raise ValueError("ISO 目录含无法识别的文件名。") from exc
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
                if item["flags"] & 128 and item["size"] % SECTOR:
                    raise ValueError("ISO 非末段文件未按扇区对齐。")
                if not item["flags"] & 128:
                    key = canonical(pending["path"])
                    if key in files:
                        raise ValueError("ISO 包含重名或大小写冲突的文件：" + key)
                    files[key] = {"path": key, "actual_path": pending["path"], "view": view,
                                  "size": sum(c["size"] for c in pending["chunks"]),
                                  "spans": self._spans(pending["chunks"]), "records": pending["chunks"]}
                    pending = None
            if pending:
                raise ValueError("ISO 多段文件没有结束记录。")
        return files

    def _scan(self):
        roots = []
        primary = False
        for sector in range(16, 272):
            block = self._read(sector * SECTOR, SECTOR)
            kind = block[0]
            if block[1:6] != b"CD001" or block[6] not in ((1, 2) if kind == 2 else (1,)):
                raise ValueError("不是有效的 ISO9660 镜像。")
            if kind in (1, 2):
                if both(block, 128, 2) != SECTOR:
                    raise ValueError("该镜像不是 PSP 使用的 2048 字节扇区格式。")
                both(block, 80, 4)
                self.descriptors.append(sector * SECTOR)
                table_size = both(block, 132, 4)
                for offset, endian in ((140, "little"), (144, "little"), (148, "big"), (152, "big")):
                    lba = int.from_bytes(block[offset:offset + 4], endian)
                    if lba:
                        self._read(lba * SECTOR, table_size)
                        self.metadata.append((lba * SECTOR, lba * SECTOR + table_size))
                if kind == 1:
                    if primary:
                        raise ValueError("ISO 包含多个主卷目录。")
                    primary = True
                view = "primary" if kind == 1 else f"supplementary_{sector}"
                joliet = kind == 2 and block[88:91] in (b"%/@", b"%/C", b"%/E")
                root = self._record(block[156:156 + block[156]], sector * SECTOR + 156)
                roots.append((root, view, joliet))
            if kind == 255:
                self.metadata.append((0, (sector + 1) * SECTOR))
                break
        else:
            raise ValueError("ISO 卷描述符没有结束标记。")
        if not primary:
            raise ValueError("ISO 缺少主卷目录。")
        for root, view, joliet in roots:
            self.views[view] = self._walk(root, view, joliet)
        self.files = self.views["primary"]
        for view, files in self.views.items():
            if set(files) != set(self.files):
                raise ValueError("ISO 主目录与附加目录的内部文件清单不一致：" + view)
            for key, info in files.items():
                self.aliases.setdefault(key, []).append(info)
        self.metadata = sorted(set(self.metadata))
        owned = {}
        for key, aliases in self.aliases.items():
            for info in aliases:
                identity = tuple((s["logical"], s["physical"], s["size"]) for s in info["spans"])
                marker = (key, identity)
                owned[marker] = info
        ranges = sorted((s["physical"], s["physical"] + s["size"], key)
                        for (key, _), info in owned.items() for s in info["spans"])
        for a, b in zip(ranges, ranges[1:]):
            if a[1] > b[0]:
                raise ValueError("ISO 内部文件的存储范围重叠。")
        for start, end, key in ranges:
            if any(start < b and a < end for a, b in self.metadata):
                raise ValueError("ISO 文件与目录元数据重叠：" + key)

    def slices(self, path, offset=0, size=None):
        return self.entry_slices(self.files[canonical(path)], offset, size)

    def read_entry(self, info, offset, size):
        return b"".join(self._read(p, n) for p, n in self.entry_slices(info, offset, size))

    def read(self, path, offset, size):
        return self.read_entry(self.files[canonical(path)], offset, size)

    def digest_entry(self, info, progress=lambda size: None):
        digest = hashlib.sha256()
        for physical, length in self.entry_slices(info):
            self.stream.seek(physical)
            while length:
                data = self.stream.read(min(length, BLOCK))
                if not data:
                    raise ValueError("内部文件被截断：" + info["path"])
                digest.update(data)
                length -= len(data)
                progress(len(data))
        return digest.hexdigest()

    def digest(self, path, progress=lambda size: None):
        return self.digest_entry(self.files[canonical(path)], progress)
