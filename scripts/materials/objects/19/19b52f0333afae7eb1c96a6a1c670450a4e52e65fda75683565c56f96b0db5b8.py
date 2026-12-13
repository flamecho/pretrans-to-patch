"""Strict TMP3 field locations proven on sideA Unity2022.3 assets."""
import struct
from inventory import string

def locations(b):
    name, p = string(b, 28)
    name_end = p
    version, p = string(b, p + 20)
    guid, p = string(b, p)
    assert version == '1.1.0'
    source = p
    mode = p + 12
    face = p + 16
    family, p = string(b, p + 20)
    style, p = string(b, p)
    numbers = p
    p += 72
    glyphs = p
    ng, = struct.unpack_from('<I', b, p)
    p += 4 + ng * 52
    chars = p
    nc, = struct.unpack_from('<I', b, p)
    p += 4 + nc * 16
    atlases = p
    na, = struct.unpack_from('<I', b, p)
    p += 4 + na * 12
    assert na == 1
    suffix = p
    p += 12
    used = p
    n, = struct.unpack_from('<I', b, p)
    p += 4 + n * 16
    free = p
    n, = struct.unpack_from('<I', b, p)
    p += 4 + n * 16
    legacy = p
    assert b[p:p + 96] == bytes(96)
    dimensions = p + 96
    assert b[p + 112:p + 128] == bytes(16)
    fallbacks = p + 128
    n, = struct.unpack_from('<I', b, fallbacks)
    creation = fallbacks + 4 + n * 12
    source_name, p = string(b, creation)
    source_guid, p = string(b, p)
    creation_numbers = p
    point_mode, point, padding, packing, width, height, selection = struct.unpack_from('<7I', b, p)
    assert point == 30 and padding == 3 and (width == height) and (width in (64, 256, 4096))
    return dict(name=name, name_end=name_end, source=source, mode=mode, face=face, numbers=numbers, glyphs=glyphs, chars=chars, atlases=atlases, suffix=suffix, used=used, free=free, legacy=legacy, dimensions=dimensions, fallbacks=fallbacks, creation=creation, creation_numbers=creation_numbers)
