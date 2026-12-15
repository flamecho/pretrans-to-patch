"""Read linked CP932 0002 fields from expanded Director 10.1 FGDM/FGDC resources."""

from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path


FIELD_RE = re.compile(rb"\x030002([0-9A-Fa-f]{8})([0-9A-Fa-f]{8})\x00([0-9A-Fa-f]+),")


@dataclass(frozen=True)
class Chunk:
    index: int
    tag: bytes
    size: int
    offset: int
    body: bytes


def decode_apple_cp932(raw: bytes) -> str:
    """Decode CP932 losslessly around malformed bytes, applying verified Apple additions."""
    text = raw.decode("cp932", errors="surrogateescape")
    return text.replace("\udc86･", "♥").replace("\uf8f0", "\u00a0")


def parse_mmap(data: bytes) -> tuple[int, list[Chunk]]:
    if len(data) < 28 or data[:4] != b"RIFX" or data[8:12] not in (b"MV93", b"MC95"):
        raise ValueError("Expected expanded Director RIFX resource with MV93/MC95 marker")
    mmap_offset = struct.unpack_from(">I", data, 24)[0]
    if mmap_offset + 20 > len(data) or data[mmap_offset:mmap_offset + 4] != b"mmap":
        raise ValueError("Invalid or missing Director mmap")
    header_size, stride, capacity, used = struct.unpack_from(">HHII", data, mmap_offset + 8)
    if header_size < 12 or stride < 12 or used > capacity:
        raise ValueError("Invalid mmap header or entry bounds")
    table_start = mmap_offset + 8 + header_size
    table_end = mmap_offset + 8 + struct.unpack_from(">I", data, mmap_offset + 4)[0]
    if table_start + used * stride > table_end or table_end > len(data):
        raise ValueError("mmap entries extend beyond declared chunk size")
    chunks = []
    for index in range(used):
        position = table_start + index * stride
        tag, size, offset = struct.unpack_from(">4sII", data, position)
        if offset + 8 + size > len(data):
            raise ValueError(f"Chunk {index} extends past resource end")
        if data[offset:offset + 4] != tag or struct.unpack_from(">I", data, offset + 4)[0] != size:
            raise ValueError(f"mmap tag/size does not match chunk {index}")
        chunks.append(Chunk(index, tag, size, offset, data[offset + 8:offset + 8 + size]))
    return mmap_offset, chunks


def linked_xmed_slots(chunks: list[Chunk]) -> tuple[dict[int, tuple[int, int, int]], list[dict]]:
    keys = [chunk for chunk in chunks if chunk.tag == b"KEY*"]
    casts = [chunk for chunk in chunks if chunk.tag == b"CAS*"]
    if len(keys) != 1 or not casts:
        raise ValueError(f"Expected one KEY* and at least one CAS*, found {len(keys)} and {len(casts)}")
    body = keys[0].body
    if len(body) < 12:
        raise ValueError("Truncated KEY* header")
    header_size, stride, capacity, used = struct.unpack_from(">HHII", body)
    if header_size < 12 or stride < 12 or used > capacity or header_size + used * stride > len(body):
        raise ValueError("Invalid KEY* table")
    links = {}
    for position in range(header_size, header_size + used * stride, stride):
        child, owner, tag = struct.unpack_from(">II4s", body, position)
        if tag != b"XMED":
            continue
        if child >= len(chunks) or chunks[child].tag != b"XMED":
            raise ValueError(f"KEY* points to non-XMED child chunk {child}")
        if owner in links:
            raise ValueError(f"Duplicate XMED owner in KEY*: {owner}")
        links[owner] = child
    slots = {}
    missing = []
    for cast in casts:
        if len(cast.body) % 4:
            raise ValueError("CAS* slot list has a partial member identifier")
        for slot, (owner,) in enumerate(struct.iter_unpack(">I", cast.body), 1):
            child = links.get(owner)
            if child is None:
                missing.append({"cast_index": cast.index, "slot": slot})
                continue
            if child in slots:
                raise ValueError(f"XMED chunk {child} occurs more than once in CAS* order")
            slots[child] = (cast.index, slot, owner)
    return slots, missing


def parse_0002_fields(body: bytes, *, chunk_index: int, chunk_offset: int) -> list[dict]:
    fields = []
    logical_cursor = 0
    for match in FIELD_RE.finditer(body):
        outer_length = int(match.group(1), 16)
        logical_offset = int(match.group(2), 16)
        text_byte_length = int(match.group(3), 16)
        text_start = match.end()
        text_end = text_start + text_byte_length
        if logical_offset != logical_cursor:
            raise ValueError(
                f"XMED chunk {chunk_index} logical offset {logical_offset} != accumulated {logical_cursor}"
            )
        if outer_length != text_byte_length + len(match.group(3)) + 3:
            raise ValueError(f"XMED chunk {chunk_index} has inconsistent 0002 length field")
        if text_end >= len(body) or body[text_end] != 0x03:
            raise ValueError(f"XMED chunk {chunk_index} is missing the 0002 end marker")
        raw_text = body[text_start:text_end]
        fields.append({
            "chunk_index": chunk_index,
            "chunk_body_offset": text_start,
            "resource_offset": chunk_offset + 8 + text_start,
            "logical_offset": logical_offset,
            "outer_length": outer_length,
            "text_byte_length": text_byte_length,
            "text_byte_length_hex": match.group(3).decode("ascii"),
            "raw_base64": base64.b64encode(raw_text).decode("ascii"),
            "source_text": decode_apple_cp932(raw_text),
        })
        logical_cursor += text_byte_length
    if b"\x030002" in body and not fields:
        raise ValueError(f"XMED chunk {chunk_index} contains unsupported 0002 framing")
    return fields


def read_resource(data: bytes, member_name: str = "") -> dict:
    mmap_offset, chunks = parse_mmap(data)
    slots, missing_slots = linked_xmed_slots(chunks)
    fields = []
    xmed_chunks = 0
    for chunk in chunks:
        if chunk.tag != b"XMED":
            continue
        xmed_chunks += 1
        cast_index, slot, owner = slots.get(chunk.index, (None, None, None))
        records = parse_0002_fields(chunk.body, chunk_index=chunk.index, chunk_offset=chunk.offset)
        for record in records:
            record.update({
                "member": member_name,
                "cast_index": cast_index,
                "cast_slot": slot,
                "cast_owner": owner,
                "text_classification": "unclassified",
            })
            fields.append(record)
    return {
        "resource_marker": data[8:12].decode("ascii"),
        "mmap_offset": mmap_offset,
        "chunk_count": len(chunks),
        "xmed_chunk_count": xmed_chunks,
        "unmatched_cas_slots": missing_slots,
        "fields": fields,
    }


def self_test() -> None:
    from test_director_10_mmap import run_tests
    run_tests()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resource", nargs="?", help="expanded .dir/.cst RIFX resource")
    parser.add_argument("--describe", action="store_true", help="print input, output and validation scope")
    parser.add_argument("--self-test", action="store_true", help="run synthetic standard-library tests")
    args = parser.parse_args()
    if args.describe:
        print("Input: one expanded Director RIFX MV93/MC95 resource; no package extraction or game launch.")
        print("Output: JSON; linked XMED 0002 fields with CAS* slots, raw CP932 bytes and resource offsets.")
        print("Checks: mmap/KEY*/CAS* links, 0002 logical offsets, byte lengths, and end markers.")
        print("Not verified: visible text, choices vs notes, click/page boundaries, reachability, or full-game coverage.")
        return 0
    if args.self_test:
        self_test()
        return 0
    if not args.resource:
        parser.error("provide an expanded resource path, --describe, or --self-test")
    path = Path(args.resource)
    result = read_resource(path.read_bytes(), path.name)
    json.dump(result, sys.stdout, ensure_ascii=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
