"""Bounded, read-only access to one explicitly selected ZIP member.

The opt-in name-mismatch path is for diagnosed local/central filename defects.
It supports unencrypted Stored/Deflate members only, not ZIP64 local sizes.
It does not extract paths, repair the archive, or infer a member by fuzzy name.
Use sequentially: this function temporarily seeks the ZipFile's underlying file.
"""
from __future__ import annotations

import hashlib
import struct
import zipfile
import zlib


class ZipReadError(ValueError):
    pass


def _need(condition, message):
    if not condition:
        raise ZipReadError(message)


def read_member(archive, member_index, *, max_uncompressed_bytes,
                allow_local_name_mismatch=False, expected_sha256=None):
    """Return (bytes, proof) after header, extent, size, EOF and CRC checks.

Select the central-directory ordinal, never an inferred filesystem path. The
caller must set a title-appropriate allocation cap and inspect the declared
source/provenance separately. No input archive or game directory is modified.
"""
    _need(isinstance(archive, zipfile.ZipFile), "Expected an open ZipFile")
    infos = archive.infolist()
    _need(type(member_index) is int and 0 <= member_index < len(infos), "Invalid member index")
    _need(type(max_uncompressed_bytes) is int and max_uncompressed_bytes >= 0, "Invalid allocation cap")
    info = infos[member_index]
    name = info.orig_filename
    _need(name == info.filename and name and not info.is_dir(), "Invalid or directory member")
    _need(not name.startswith('/') and '\\' not in name and ':' not in name and
          all(part and part not in ('.', '..') for part in name.split('/')), "Unsafe central member name")
    _need(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "Unsupported compression")
    _need(not info.flag_bits & 1, "Encrypted members are unsupported")
    _need(not info.flag_bits & ~0x080E, "Unsupported ZIP flags")
    _need(0 <= info.file_size <= max_uncompressed_bytes, "Declared size exceeds allocation cap")
    packed_cap = max_uncompressed_bytes + max_uncompressed_bytes // 100 + 65536
    _need(0 <= info.compress_size <= packed_cap, "Compressed size exceeds allocation cap")
    _need(info.file_size < 0xFFFFFFFF and info.compress_size < 0xFFFFFFFF, "ZIP64 sizes unsupported")
    _need(len({item.header_offset for item in infos}) == len(infos), "Aliased local headers")
    fp = archive.fp
    _need(fp is not None, "Closed ZIP archive")
    saved_position = fp.tell()
    try:
        fp.seek(info.header_offset)
        header = fp.read(30)
        _need(len(header) == 30, "Truncated local header")
        magic, _, flags, method, _, _, crc, packed_size, raw_size, name_len, extra_len = struct.unpack('<IHHHHHIIIHH', header)
        _need(magic == 0x04034B50, "Wrong local signature")
        permitted_flag_difference = 0x0800 if allow_local_name_mismatch else 0
        _need(not (flags ^ info.flag_bits) & ~permitted_flag_difference, "Local/central flags differ")
        _need(not flags & 1 and method == info.compress_type, "Local encryption/compression differs")
        _need(packed_size != 0xFFFFFFFF and raw_size != 0xFFFFFFFF, "ZIP64 local header unsupported")
        if flags & 8:
            _need(crc in (0, info.CRC) and packed_size in (0, info.compress_size) and
                  raw_size in (0, info.file_size), "Descriptor local sizes/CRC disagree")
        else:
            _need((crc, packed_size, raw_size) == (info.CRC, info.compress_size, info.file_size),
                  "Local/central sizes or CRC differ")
        raw_name = fp.read(name_len)
        _need(len(raw_name) == name_len, "Truncated local name")
        try:
            local_name = raw_name.decode('utf-8' if flags & 0x0800 else 'cp437')
        except UnicodeDecodeError:
            local_name = None
        name_mismatch = local_name != name
        _need(not name_mismatch or allow_local_name_mismatch, "Local/central names differ; explicit opt-in required")
        data_start = info.header_offset + 30 + name_len + extra_len
        next_start = min([archive.start_dir] + [item.header_offset for item in infos
                                              if item.header_offset > info.header_offset])
        _need(0 <= info.header_offset < data_start <= next_start and
              data_start + info.compress_size <= next_start, "Member overlaps another header/directory")
        fp.seek(data_start)
        packed = fp.read(info.compress_size)
        _need(len(packed) == info.compress_size, "Truncated compressed member")
        if method == zipfile.ZIP_STORED:
            output = packed
        else:
            inflater = zlib.decompressobj(-15)
            try:
                output = inflater.decompress(packed, info.file_size + 1)
            except zlib.error as error:
                raise ZipReadError('Invalid deflate stream') from error
            _need(inflater.eof and not inflater.unused_data and not inflater.unconsumed_tail,
                  "Incomplete, trailing or overlong deflate stream")
        _need(len(output) == info.file_size, "Uncompressed size differs")
        _need(zlib.crc32(output) & 0xFFFFFFFF == info.CRC, "Member CRC differs")
        digest = hashlib.sha256(output).hexdigest()
        _need(expected_sha256 is None or digest == expected_sha256, "Member SHA-256 differs")
        return output, {
            'member_index': member_index, 'central_name': name, 'local_name': local_name,
            'local_name_mismatch': name_mismatch, 'header_offset': info.header_offset,
            'compression': method, 'bytes': len(output), 'sha256': digest,
            'crc32': f'{info.CRC:08x}', 'archive_modified': False,
        }
    finally:
        fp.seek(saved_position)
