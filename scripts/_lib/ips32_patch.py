"""Read IPS32 and reconstruct fixed-size in-memory bytes, without writing files.

Supports literal and RLE records. Refuses overlap, optional trailers and image
growth. Source identity, NSO decompression/relocations and loader addressing are
caller responsibilities; no platform-specific offset bias is inferred.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Ips32Record:
    offset: int
    data: bytes


def _validated_records(records: Iterable[Ips32Record]) -> list[Ips32Record]:
    result = list(records)
    for record in result:
        if not isinstance(record, Ips32Record):
            raise ValueError("Expected Ips32Record entries")
        if type(record.offset) is not int or not 0 <= record.offset <= 0xFFFFFFFF:
            raise ValueError("IPS32 offset is outside the 32-bit range")
        if not isinstance(record.data, bytes) or not 1 <= len(record.data) <= 65535:
            raise ValueError("IPS32 record must contain 1..65535 bytes")
        if record.offset + len(record.data) > 0x100000000:
            raise ValueError("IPS32 record crosses its 32-bit address space")
    previous_end = -1
    for record in sorted(result, key=lambda item: item.offset):
        if record.offset < previous_end:
            raise ValueError("Overlapping IPS32 records are unsupported")
        previous_end = record.offset + len(record.data)
    return result


def parse_ips32(blob: bytes) -> list[Ips32Record]:
    """Read the supported IPS32/EEOF subset, failing on ambiguous input."""
    if not isinstance(blob, bytes) or not blob.startswith(b"IPS32"):
        raise ValueError("Expected IPS32 header; classic IPS is a separate format")
    position = 5
    records = []
    while True:
        if position + 4 > len(blob):
            raise ValueError("Missing IPS32 EEOF marker")
        if blob[position:position + 4] == b"EEOF":
            if position + 4 != len(blob):
                raise ValueError("IPS32 trailers or trailing bytes are unsupported")
            return _validated_records(records)
        if position + 6 > len(blob):
            raise ValueError("Truncated IPS32 record header")
        offset = int.from_bytes(blob[position:position + 4], "big")
        size = int.from_bytes(blob[position + 4:position + 6], "big")
        position += 6
        if size:
            if position + size > len(blob):
                raise ValueError("Truncated IPS32 literal payload")
            data = blob[position:position + size]
            position += size
        else:
            if position + 3 > len(blob):
                raise ValueError("Truncated IPS32 RLE payload")
            repeat = int.from_bytes(blob[position:position + 2], "big")
            if repeat == 0:
                raise ValueError("Zero-length IPS32 RLE is unsupported")
            data = bytes([blob[position + 2]]) * repeat
            position += 3
        records.append(Ips32Record(offset, data))


def apply_ips32(
    source: bytes,
    records: Iterable[Ips32Record],
    *,
    source_offset_bias: int,
) -> bytes:
    """Return a fixed-size image: source index = IPS32 offset - explicit bias.

    Bias may be zero or negative if independently established for this source
    representation. It is never chosen from the file extension or platform.
    """
    if not isinstance(source, bytes):
        raise ValueError("Source must be immutable bytes")
    if type(source_offset_bias) is not int:
        raise ValueError("source_offset_bias must be an explicit integer")
    checked = _validated_records(records)
    spans = []
    for record in checked:
        start = record.offset - source_offset_bias
        end = start + len(record.data)
        if start < 0 or end > len(source):
            raise ValueError("IPS32 record is outside the fixed source image")
        spans.append((start, end, record.data))
    output = bytearray(source)
    for start, end, data in spans:
        output[start:end] = data
    return bytes(output)
