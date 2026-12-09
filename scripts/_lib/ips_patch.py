"""Read classic IPS and apply guarded, fixed-size patches to in-memory bytes.

This supports PATCH/EOF, literal records and RLE records. It deliberately
rejects IPS32, overlapping records and optional truncation trailers. The caller
must establish source identity and the loader's address mapping independently.
No files are modified and no address bias is inferred.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class IpsRecord:
    offset: int
    data: bytes


def _validated_records(records: Iterable[IpsRecord]) -> list[IpsRecord]:
    result = list(records)
    for record in result:
        if not isinstance(record, IpsRecord):
            raise ValueError("Expected IpsRecord entries")
        if type(record.offset) is not int or not 0 <= record.offset <= 0xFFFFFF:
            raise ValueError("IPS record offset is outside the 24-bit range")
        if not isinstance(record.data, bytes) or not 1 <= len(record.data) <= 0xFFFF:
            raise ValueError("IPS record must contain 1..65535 bytes")
    previous_end = -1
    for record in sorted(result, key=lambda item: item.offset):
        if record.offset < previous_end:
            raise ValueError("Overlapping IPS records are unsupported")
        previous_end = record.offset + len(record.data)
    return result


def parse_ips(blob: bytes) -> list[IpsRecord]:
    """Decode the supported classic-IPS subset; reject ambiguous input."""
    if not isinstance(blob, bytes) or not blob.startswith(b"PATCH"):
        raise ValueError("Expected a classic PATCH header; IPS32 is unsupported")
    records: list[IpsRecord] = []
    position = 5
    while True:
        if position + 3 > len(blob):
            raise ValueError("Missing IPS EOF marker")
        if blob[position : position + 3] == b"EOF":
            if position + 3 != len(blob):
                raise ValueError("IPS truncation trailers or trailing bytes are unsupported")
            return _validated_records(records)
        if position + 5 > len(blob):
            raise ValueError("Truncated IPS record header")
        offset = int.from_bytes(blob[position : position + 3], "big")
        size = int.from_bytes(blob[position + 3 : position + 5], "big")
        position += 5
        if size:
            if position + size > len(blob):
                raise ValueError("Truncated IPS literal payload")
            data = blob[position : position + size]
            position += size
        else:
            if position + 3 > len(blob):
                raise ValueError("Truncated IPS RLE payload")
            repeat = int.from_bytes(blob[position : position + 2], "big")
            if repeat == 0:
                raise ValueError("Zero-length IPS RLE is unsupported")
            data = bytes([blob[position + 2]]) * repeat
            position += 3
        records.append(IpsRecord(offset, data))


def apply_ips(
    source: bytes,
    records: Iterable[IpsRecord],
    *,
    source_offset_bias: int,
) -> bytes:
    """Return fixed-size patched bytes using source index = IPS offset - bias.

    The explicit bias may be zero. It is a property of the inspected target
    loader/source representation, not a default for a platform or extension.
    Out-of-bounds writes, growth and negative source indices are rejected.
    """
    if not isinstance(source, bytes):
        raise ValueError("Source must be immutable bytes")
    if type(source_offset_bias) is not int:
        raise ValueError("source_offset_bias must be an explicit integer")
    checked = _validated_records(records)
    ranges = []
    for record in checked:
        start = record.offset - source_offset_bias
        end = start + len(record.data)
        if start < 0 or end > len(source):
            raise ValueError("IPS record is outside the fixed source image")
        ranges.append((start, end, record.data))
    result = bytearray(source)
    for start, end, data in ranges:
        result[start:end] = data
    return bytes(result)
