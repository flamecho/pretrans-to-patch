"""Read a supported single-track DiscJuggler v3 ISO without copying the image.

Usage:
  python cdi_iso9660.py image.cdi list
  python cdi_iso9660.py image.cdi extract MEMBER --output NEW_FILE [--iso-offset OFFSET]

Supports one-session, one-track CDI v3 images with 2048-byte Mode 1 sectors and
an ISO9660 primary volume at track LBA 16. It does not support audio/mixed tracks,
other sector modes, Joliet, Rock Ridge, UDF, multiple extents, or interleaving.
"""
import argparse
import json
from pathlib import Path
import struct

from _lib.safeio import preflight_targets, write_new
from iso9660 import SECTOR, parse_record

CDI_V3 = 0x80000005
CDI_MARKER = b"\x00\x00\x01\x00\x00\x00\xff\xff\xff\xff"
MAX_DESCRIPTOR_BYTES = 1024 * 1024
MAX_VOLUME_DESCRIPTORS = 64


def _u16(data, offset):
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]


def _dual(data, little, big, fmt):
    left = struct.unpack_from("<" + fmt, data, little)[0]
    right = struct.unpack_from(">" + fmt, data, big)[0]
    if left != right:
        raise ValueError("ISO endian mirrors differ")
    return left


def _read_track(descriptor, descriptor_offset):
    if len(descriptor) < 8 or _u16(descriptor, 0) != 1 or _u16(descriptor, 2) != 1:
        raise ValueError("Only one-session, one-track CDI images are supported")
    position = 4
    extension = _u32(descriptor, position)
    position += 4
    if extension:
        position += 8
    for _ in range(2):
        if descriptor[position:position + len(CDI_MARKER)] != CDI_MARKER:
            raise ValueError("Invalid CDI track marker")
        position += len(CDI_MARKER)
    position += 4
    if position >= len(descriptor):
        raise ValueError("Truncated CDI track name length")
    name_length = descriptor[position]
    position += 1 + name_length + 11 + 4 + 4
    if position + 4 > len(descriptor):
        raise ValueError("Truncated CDI track descriptor")
    marker_value = _u32(descriptor, position)
    position += 4
    if marker_value == 0x80000000:
        position += 8
    position += 2
    if position + 8 > len(descriptor):
        raise ValueError("Truncated CDI track length fields")
    pregap = _u32(descriptor, position)
    position += 4
    length = _u32(descriptor, position)
    position += 4 + 6
    if position + 4 > len(descriptor):
        raise ValueError("Truncated CDI track mode")
    mode = _u32(descriptor, position)
    position += 4 + 12
    if position + 8 > len(descriptor):
        raise ValueError("Truncated CDI track address fields")
    start_lba = _u32(descriptor, position)
    position += 4
    total_length = _u32(descriptor, position)
    position += 4 + 16
    if position + 4 > len(descriptor):
        raise ValueError("Truncated CDI sector-size code")
    sector_size_code = _u32(descriptor, position)
    position += 4 + 29 + 5
    if position + 4 > len(descriptor):
        raise ValueError("Truncated CDI track terminator")
    track_terminator = _u32(descriptor, position)
    position += 4
    if track_terminator == 0xFFFFFFFF:
        position += 78
    sector_size = {0: 2048, 1: 2336, 2: 2352}.get(sector_size_code)
    if sector_size is None:
        raise ValueError(f"Unsupported CDI sector size code: {sector_size_code}")
    if position > len(descriptor):
        raise ValueError("CDI track record exceeds descriptor bounds")
    return {
        "mode": mode,
        "pregap": pregap,
        "length": length,
        "start_lba": start_lba,
        "total_length": total_length,
        "sector_size": sector_size,
        "descriptor_offset": descriptor_offset,
        "record_end": descriptor_offset + position,
    }


class CDIISO:
    """Bounded read-only ISO9660 view over a verified CDI v3 data track."""

    def __init__(self, image, name_encoding="cp932"):
        self.path = Path(image).resolve(strict=True)
        self.size = self.path.stat().st_size
        if name_encoding not in {"ascii", "cp932"}:
            raise ValueError("Name encoding must be ascii or cp932")
        self.name_encoding = name_encoding
        with self.path.open("rb") as stream:
            if self.size < 8:
                raise ValueError("CDI file is too short")
            stream.seek(-8, 2)
            footer = stream.read(8)
            self.version, descriptor_offset = struct.unpack("<II", footer)
            if self.version != CDI_V3:
                raise ValueError("Only the verified DiscJuggler v3.0 layout is supported")
            if not 0 <= descriptor_offset <= self.size - 8:
                raise ValueError("CDI descriptor offset is outside the image")
            descriptor_length = self.size - descriptor_offset - 8
            if not 8 <= descriptor_length <= MAX_DESCRIPTOR_BYTES:
                raise ValueError("CDI descriptor length is outside supported bounds")
            stream.seek(descriptor_offset)
            descriptor = stream.read(descriptor_length)
        if len(descriptor) != descriptor_length:
            raise ValueError("Truncated CDI descriptor")
        self.track = _read_track(descriptor, descriptor_offset)
        if self.track["start_lba"] or self.track["mode"] != 1 or self.track["sector_size"] != SECTOR:
            raise ValueError("Only 2048-byte Mode 1 data tracks are supported")
        if self.track["total_length"] != self.track["pregap"] + self.track["length"]:
            raise ValueError("CDI track lengths do not close")
        if self.track["total_length"] * self.track["sector_size"] != descriptor_offset:
            raise ValueError("CDI track payload does not meet the descriptor offset")
        self.iso_base = self.track["pregap"] * self.track["sector_size"]
        track_end = self.iso_base + self.track["length"] * self.track["sector_size"]
        if track_end > descriptor_offset:
            raise ValueError("ISO track extends into the CDI descriptor")
        self.volume_bytes = self.track["length"] * SECTOR
        self.volume_sectors = self._read_volume_descriptors()
        self.volume_bytes = self.volume_sectors * SECTOR
        if self.volume_bytes > self.track["length"] * SECTOR:
            raise ValueError("ISO volume extends beyond the data track")

    def _read_at_iso_offset(self, offset, size):
        if not isinstance(offset, int) or not isinstance(size, int) or offset < 0 or size < 0:
            raise ValueError("Invalid ISO byte range")
        if offset + size > self.volume_bytes:
            raise ValueError("ISO range extends beyond declared volume space")
        with self.path.open("rb") as stream:
            stream.seek(self.iso_base + offset)
            data = stream.read(size)
        if len(data) != size:
            raise ValueError("Truncated ISO data")
        return data

    def _read_volume_descriptors(self):
        primary = None
        terminated = False
        for number in range(MAX_VOLUME_DESCRIPTORS):
            descriptor = self._read_at_iso_offset((16 + number) * SECTOR, SECTOR)
            if descriptor[1:6] != b"CD001" or descriptor[6] != 1:
                raise ValueError("Invalid ISO volume descriptor sequence")
            if descriptor[0] != (1 if number == 0 else 255):
                raise ValueError('Expected only primary descriptor and terminator')
            if descriptor[0] == 1:
                if primary is not None:
                    raise ValueError("Multiple ISO primary volume descriptors")
                primary = descriptor
            if descriptor[0] == 255:
                terminated = True
                break
        if primary is None or not terminated:
            raise ValueError("ISO primary volume descriptor or terminator missing")
        volume_sectors = _dual(primary, 80, 84, "I")
        if volume_sectors <= 16 + number:
            raise ValueError("ISO volume is too short for its descriptors")
        if _dual(primary, 128, 130, "H") != SECTOR:
            raise ValueError("Unsupported ISO logical block size")
        root_length = primary[156]
        if not root_length:
            raise ValueError("ISO root directory record is missing")
        self.root = parse_record(primary[156:156 + root_length])
        if not self.root['flags'] & 2 or self.root['name'] != b'\0':
            raise ValueError('Invalid ISO root')
        self.volume_descriptor_count = number + 1
        self.volume_identifier = primary[40:72].decode("ascii", "strict").rstrip(" ")
        return volume_sectors

    def read_file(self, record):
        offset, size = record["offset"], record["bytes"]
        if not 0 <= offset <= offset + size <= self.volume_bytes:
            raise ValueError("ISO member extent outside declared volume space")
        return self._read_at_iso_offset(offset, size)

    def walk(self):
        stack = [("", self.root)]
        visited = set()
        while stack:
            prefix, directory = stack.pop()
            extent = (directory["offset"], directory["bytes"])
            if extent in visited:
                raise ValueError("Cyclic or repeated ISO directory")
            visited.add(extent)
            data = self.read_file(directory)
            position = 0
            while position < len(data):
                length = data[position]
                if not length:
                    position = (position // SECTOR + 1) * SECTOR
                    continue
                if position + length > len(data) or position // SECTOR != (position + length - 1) // SECTOR:
                    raise ValueError("ISO record crosses directory or sector extent")
                record = parse_record(data[position:position + length])
                position += length
                if record["name"] in (b"\x00", b"\x01"):
                    continue
                name = record["name"].decode(self.name_encoding, "strict")
                if name in ("", ".", "..") or "/" in name or "\\" in name:
                    raise ValueError("Invalid ISO primary-volume file identifier")
                path = prefix + name
                if record['offset'] + record['bytes'] > self.volume_bytes:
                    raise ValueError('ISO member outside volume')
                if record["flags"] & 2:
                    stack.append((path + "/", record))
                else:
                    yield path, record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--name-encoding", choices=("ascii", "cp932"), default="cp932")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="Print member paths and exact ISO extents as JSON")
    extract = commands.add_parser("extract", help="Extract one exact member without overwriting")
    extract.add_argument("member")
    extract.add_argument("--output", type=Path, required=True)
    extract.add_argument("--iso-offset", type=int, help="Disambiguate duplicate exact member identifiers")
    args = parser.parse_args()
    iso = CDIISO(args.image, args.name_encoding)
    rows = list(iso.walk())
    if args.command == "list":
        print(json.dumps({
            "cdi_version": f"0x{iso.version:08X}",
            "track": iso.track,
            "iso_base": iso.iso_base,
            "volume_identifier": iso.volume_identifier,
            "volume_sectors": iso.volume_sectors,
            "volume_descriptor_count": iso.volume_descriptor_count,
            "files": [{"path": name, "offset": record["offset"], "bytes": record["bytes"]} for name, record in rows],
        }, ensure_ascii=False, indent=2))
        return
    selected = [record for name, record in rows if name == args.member]
    if args.iso_offset is not None:
        selected = [record for record in selected if record["offset"] == args.iso_offset]
    if len(selected) != 1:
        raise ValueError("Exact ISO member is missing or ambiguous; supply --iso-offset for duplicates")
    destination = preflight_targets([args.output], [iso.path])[0]
    payload = iso.read_file(selected[0])
    write_new(destination, payload)
    print(json.dumps({"path": str(destination), "bytes": len(payload), "iso_offset": selected[0]["offset"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
