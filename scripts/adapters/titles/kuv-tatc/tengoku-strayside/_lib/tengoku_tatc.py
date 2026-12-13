"""Strict readers for the verified Tengoku Switch KUV and interaction tables."""

from collections import Counter
import re
import struct


def parse_kuv(data):
    if len(data) < 0x64 or data[:8] != b"\xc1\xab\xde\xc0KUV ":
        raise ValueError("Not the verified KUV/TATC variant")
    header = struct.unpack_from("<24I", data)
    descriptor, count, pool_start = header[3], header[4], header[16]
    start, size = header[18:20]
    if descriptor + count * 8 != header[11] or start + size != len(data):
        raise ValueError("KUV table/code lengths do not close")
    if not 0x64 <= descriptor <= pool_start <= header[17] <= start < len(data):
        raise ValueError("KUV table order is invalid")
    pool = []
    for index in range(count):
        offset, length = struct.unpack_from("<II", data, descriptor + index * 8)
        absolute = pool_start + offset
        if length % 2 or absolute + length + 2 > header[17]:
            raise ValueError(f"Invalid UTF16 pool slice {index}")
        if data[absolute + length:absolute + length + 2] != b"\x00\x00":
            raise ValueError(f"Missing UTF16 pool terminator {index}")
        pool.append(data[absolute:absolute + length].decode("utf-16-le"))
    pos = start
    stack = []
    calls = []
    counts = Counter()
    if data[pos:pos + 9] != b"\x2e" + bytes(8):
        raise ValueError("Unexpected KUV code prologue")
    counts["prologue"] += 1
    pos += 9
    while pos < len(data):
        opcode = data[pos]
        if opcode == 0x0E:
            if pos + 5 > len(data):
                raise ValueError("Truncated KUV push")
            index = struct.unpack_from(">I", data, pos + 1)[0]
            if index >= len(pool):
                raise ValueError(f"KUV push index outside pool: {index}")
            stack.append(index)
            counts["string_push"] += 1
            pos += 5
        elif opcode == 0x2B:
            if data[pos:pos + 2] != b"\x2b\x2c" or pos + 4 > len(data):
                raise ValueError("Unexpected KUV invoke header")
            argc = struct.unpack_from("<H", data, pos + 2)[0]
            if len(stack) != argc + 1:
                raise ValueError(f"KUV stack mismatch at {pos:#x}: {len(stack)}/{argc}")
            calls.append({
                "offset": pos, "command": pool[stack[-1]],
                "argument_indices": stack[:-1],
                "arguments": [pool[index] for index in stack[:-1]],
            })
            stack = []
            counts["invoke"] += 1
            pos += 4
        elif opcode == 0x2D:
            if stack or pos + 1 != len(data):
                raise ValueError("KUV terminator does not end the code")
            counts["end"] += 1
            pos += 1
        else:
            raise ValueError(f"Unclassified KUV opcode {opcode:#x} at {pos:#x}")
    if counts["end"] != 1:
        raise ValueError("KUV code has no final terminator")
    return pool, calls, dict(counts)


def select_default_variant(text):
    pieces = re.split(r"#T([012])", text)
    if len(pieces) == 1:
        return text, False
    selected = [pieces[0]]
    for index in range(1, len(pieces), 2):
        if pieces[index] in {"0", "1"}:
            selected.append(pieces[index + 1])
    return "".join(selected), True


def clean_text(text, default_name):
    for pattern in (r"#C\([^)]*\)", r"#R\([^)]*\)", r"#P\([^)]*\)"):
        text = re.sub(pattern, "", text)
    text = text.replace("${FirstName}", default_name)
    text = re.sub(r"\r?\n[ \t\u3000]*", "", text).replace("\r", "")
    text = text.replace("\ufeff", "").strip(" \t")
    if re.search(r"#[A-Za-z]|\$\{", text):
        raise ValueError(f"Unresolved display syntax: {text!r}")
    return text


def parse_interactions(data):
    """Read all records by root references, never by scanning UTF16 markers.

    This narrow schema is for the supplied cusvo_serihu.rson: one u8-count
    root array with backwards u16 references to u8-count object nodes. Objects
    store value references, key references and their hash trailer in that order.
    Decode the dialogue/character strings and the source record index.
    """
    if data[:4] != b"RSON" or struct.unpack_from("<I", data, 4)[0] != len(data):
        raise ValueError("Unexpected interaction RSON header")
    root = struct.unpack_from("<I", data, 8)[0]
    if data[root] != 0xC8 or data[root + 2] != 1:
        raise ValueError("Unexpected interaction array representation")
    count = data[root + 1]
    if root + 3 + count * 2 != len(data):
        raise ValueError("Interaction root array does not close")

    def read_string(offset):
        if not 16 <= offset < root or data[offset] != 0x88:
            raise ValueError(f"Expected a short UTF16 string node at {offset:#x}")
        length = data[offset + 1]
        if length % 2 or offset + 2 + length + 2 > root:
            raise ValueError("Invalid interaction UTF16 length")
        if data[offset + 2 + length:offset + 4 + length] != bytes(2):
            raise ValueError("Invalid interaction UTF16 terminator")
        return data[offset + 2:offset + 2 + length].decode("utf-16-le")

    records = []
    seen = set()
    for index in range(count):
        offset = root - struct.unpack_from("<H", data, root + 3 + index * 2)[0]
        if offset in seen or not 16 <= offset < root:
            raise ValueError("Duplicate or invalid interaction record reference")
        seen.add(offset)
        if data[offset] != 0xE8 or data[offset + 2] != 0:
            raise ValueError("Unexpected interaction object representation")
        fields = data[offset + 1]
        if offset + 3 + fields * 6 > root:
            raise ValueError("Interaction field/hash table outside root")
        refs = [offset - value for value in struct.unpack_from("<" + "H" * fields * 2, data, offset + 3)]
        keys = [read_string(value) for value in refs[fields:]]
        if len(set(keys)) != fields:
            raise ValueError("Duplicate interaction keys")
        entries = dict(zip(keys, refs[:fields]))
        result = {key: read_string(entries[key]) for key in ("台詞", "キャラ")}
        index_offset = entries["index"]
        tag = data[index_offset]
        # The compact constants interleave positive and negative values;
        # 0x43 encodes +2, not +3. These are the constants used by this table.
        small_positive = {0x40: 0, 0x41: 1, 0x43: 2, 0x45: 3, 0x47: 4}
        if tag in small_positive:
            result["index"] = small_positive[tag]
        elif tag == 0x48:
            result["index"] = data[index_offset + 1]
        else:
            raise ValueError("Unexpected interaction index representation")
        if result["index"] != index:
            raise ValueError("Interaction index differs from root record order")
        records.append({"record": index, "offset": offset, **result})
    return records
