"""Build and verify a source-only inventory for the idol title's NSP and PCK files."""
import argparse
from hashlib import md5, sha256
import json
from pathlib import Path
import struct


def digest_region(stream, offset, length, algorithm):
    digest = algorithm()
    stream.seek(offset)
    remaining = length
    while remaining:
        chunk = stream.read(min(1024 * 1024, remaining))
        if not chunk:
            raise ValueError((offset, length, "truncated member"))
        digest.update(chunk)
        remaining -= len(chunk)
    return digest.hexdigest()


def pfs0(path):
    path = Path(path)
    with path.open("rb") as stream:
        magic, count, string_size, reserved = struct.unpack("<4sIII", stream.read(16))
        if magic != b"PFS0" or count > 100000 or string_size > 10000000 or reserved:
            raise ValueError((path.name, "PFS0 header"))
        table = [struct.unpack("<QQII", stream.read(24)) for _ in range(count)]
        names = stream.read(string_size)
        data_base = stream.tell()
        members = []
        previous_end = 0
        for offset, size, name_offset, padding in table:
            if name_offset >= len(names) or padding:
                raise ValueError((path.name, "PFS0 entry"))
            name = names[name_offset:].split(b"\0", 1)[0].decode("utf-8")
            if not name or offset < previous_end or data_base + offset + size > path.stat().st_size:
                raise ValueError((path.name, name, "PFS0 range"))
            previous_end = offset + size
            category = "NCA" if name.endswith(".nca") else "ticket" if name.endswith(".tik") else "certificate" if name.endswith(".cert") else "other metadata"
            member = {"category": category, "bytes": size}
            if category == "NCA":
                member["name"] = name
                member["absolute_offset"] = data_base + offset
                member["sha256"] = digest_region(stream, data_base + offset, size, sha256)
                if name.split('.')[0] != member["sha256"][:32]:
                    raise ValueError((name, "NCA ID mismatch"))
            members.append(member)
        if previous_end != path.stat().st_size - data_base:
            raise ValueError((path.name, "PFS0 end"))
        return {"source_name": path.name, "bytes": path.stat().st_size,
                "sha256": digest_region(stream, 0, path.stat().st_size, sha256),
                "container": "PFS0", "member_count": count, "data_base": data_base,
                "members": members}


def cnmt(path, package):
    path = Path(path)
    data = path.read_bytes()
    if len(data) < 32:
        raise ValueError((path.name, "CNMT header"))
    title_id, version, meta_type, extended_size, table_count, meta_count = struct.unpack_from("<QIBxHHH", data, 0)
    table_start = 32 + extended_size
    table_end = table_start + table_count * 56
    extended_data = struct.unpack_from('<I', data, 44)[0] if meta_type == 129 else 0
    if table_start > len(data) or table_end + meta_count * 16 + extended_data + 32 != len(data):
        raise ValueError((path.name, table_start, table_count, len(data)))
    actual_nca = {member["name"]: member for member in package["members"] if member["category"] == "NCA" and not member["name"].endswith('.cnmt.nca')}
    contents = []
    for index in range(table_count):
        record = data[table_start + index * 56:table_start + (index + 1) * 56]
        expected_sha = record[:32].hex()
        content_id = record[32:48].hex()
        size = int.from_bytes(record[48:54], "little")
        content_type, id_offset = record[54:56]
        name = content_id + ".nca"
        if name not in actual_nca or actual_nca[name]["bytes"] != size or actual_nca[name]["sha256"] != expected_sha:
            raise ValueError((path.name, name, "CNMT content mismatch"))
        contents.append({"content_id": content_id, "bytes": size, "content_type": content_type,
                         "id_offset": id_offset, "sha256": expected_sha, "package_member_match": True})
    if {item["content_id"] + ".nca" for item in contents} != set(actual_nca):
        raise ValueError((path.name, "CNMT content set"))
    return {"source_name": path.name, "bytes": len(data), "sha256": sha256(data).hexdigest(),
            "title_id": f"{title_id:016x}", "version": version, "meta_type": meta_type,
            "related_title_id": f"{struct.unpack_from('<Q', data, 32)[0]:016x}",
            "table_offset": table_start, "contents": contents,
            "extended_data_bytes": extended_data, "trailing_bytes": 32}


def pck(path):
    path = Path(path)
    with path.open("rb") as stream:
        header = stream.read(100)
        if len(header) != 100:
            raise ValueError((path.name, "PCK header"))
        magic, pack_version, engine_major, engine_minor, engine_patch, flags, data_base = struct.unpack_from("<4s5IQ", header)
        count = struct.unpack_from("<I", header, 96)[0]
        if magic != b"GDPC" or pack_version != 2 or count != 5044 or data_base < 100 or flags:
            raise ValueError((path.name, "PCK identity", magic, pack_version, count, data_base))
        records = {}
        for _ in range(count):
            size_data = stream.read(4)
            if len(size_data) != 4:
                raise ValueError((path.name, "PCK table"))
            name_size = struct.unpack("<I", size_data)[0]
            name_data = stream.read(name_size)
            record_data = stream.read(36)
            if len(name_data) != name_size or len(record_data) != 36:
                raise ValueError((path.name, "PCK record"))
            name = name_data.rstrip(b"\0").decode("utf-8")
            offset, length, expected_md5, entry_flags = struct.unpack("<QQ16sI", record_data)
            if not name or name in records or entry_flags != 0 or data_base + offset + length > path.stat().st_size:
                raise ValueError((path.name, name, "PCK extent"))
            records[name] = {"name": name, "offset": offset, "bytes": length,
                             "absolute_offset": data_base + offset,
                             "md5": expected_md5.hex(), "flags": entry_flags}
        table_end = stream.tell()
        if table_end > data_base:
            raise ValueError((path.name, "PCK table padding"))
        stream.seek(table_end)
        if any(stream.read(data_base - table_end)):
            raise ValueError((path.name, "PCK table padding"))
        previous_end = data_base
        for member in sorted(records.values(), key=lambda item: item['offset']):
            position = member['absolute_offset']
            if position != (previous_end + 15) // 16 * 16:
                raise ValueError((path.name, member['name'], 'PCK alignment or overlap'))
            if digest_region(stream, position, member['bytes'], md5) != member['md5']:
                raise ValueError((path.name, member['name'], 'PCK MD5 mismatch'))
            previous_end = position + member['bytes']
        if (previous_end + 15) // 16 * 16 != path.stat().st_size:
            raise ValueError((path.name, 'PCK end'))
        return {"source_name": path.name, "bytes": path.stat().st_size,
                "sha256": digest_region(stream, 0, path.stat().st_size, sha256),
                "format": f"Godot {engine_major}.{engine_minor}.{engine_patch} PCK v{pack_version}",
                "member_count": count, "data_base": data_base, "members": records}


def build(base_nsp, update_nsp, base_cnmt, update_cnmt, base_pck, effective_pck):
    base_package = pfs0(base_nsp)
    update_package = pfs0(update_nsp)
    base_metadata = cnmt(base_cnmt, base_package)
    update_metadata = cnmt(update_cnmt, update_package)
    if (base_metadata['title_id'], base_metadata['version'], base_metadata['meta_type']) != ('0100c6b028f38000', 0, 128):
        raise ValueError('Unexpected application')
    if (update_metadata['title_id'], update_metadata['version'], update_metadata['meta_type']) != ('0100c6b028f38800', 65536, 129):
        raise ValueError('Unexpected patch')
    if base_metadata['related_title_id'] != update_metadata['title_id'] or update_metadata['related_title_id'] != base_metadata['title_id']:
        raise ValueError('Application and patch mismatch')
    base_archive = pck(base_pck)
    effective_archive = pck(effective_pck)
    base_members = base_archive["members"]
    effective_members = effective_archive["members"]
    names = sorted(set(base_members) | set(effective_members))
    differences = []
    for name in names:
        before = base_members.get(name)
        after = effective_members.get(name)
        if not before or not after or (before['bytes'], before['md5']) != (after['bytes'], after['md5']):
            differences.append({"name": name,
                                "base": {key: before[key] for key in ("offset", "bytes", "md5")} if before else None,
                                "effective": {key: after[key] for key in ("offset", "bytes", "md5")} if after else None})
    return {"format": "idol-ns-source-inventory/1", "packages": [base_package, update_package],
            "cnmt": [base_metadata, update_metadata],
            "pck": [{**archive, "role": role, "members": list(archive["members"].values()), "all_md5_verified": True}
                    for role, archive in [('base', base_archive), ('effective', effective_archive)]],
            "pck_differences": {"count": len(differences), "entries": differences}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base_nsp", type=Path)
    parser.add_argument("update_nsp", type=Path)
    parser.add_argument("base_cnmt", type=Path)
    parser.add_argument("update_cnmt", type=Path)
    parser.add_argument("base_pck", type=Path)
    parser.add_argument("effective_pck", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    document = build(args.base_nsp, args.update_nsp, args.base_cnmt, args.update_cnmt,
                     args.base_pck, args.effective_pck)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(document, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"output": args.output.name,
                      "pck_members": [archive["member_count"] for archive in document["pck"]],
                      "pck_differences": document["pck_differences"]["count"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
