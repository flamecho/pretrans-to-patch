"""Encode the aligned, single-mip Unity Switch Alpha8 block layout."""


def encode_alpha8(
    top_down_alpha: bytes, texture: dict, platform: int, *, expected_stream_size: int
) -> bytes:
    """Encode an 8-bit alpha plane without resizing or changing the typetree.

    Deliberately accepts only the confirmed block-linear contract. Pass the
    existing stream extent's size. Reopen the saved bundle and compare the
    decoded alpha plane using an independent reader before accepting it.
    """
    if int(platform) != 38 or texture.get("m_TextureFormat") != 1:
        raise ValueError("expected Unity Switch Alpha8")
    if not texture.get("m_IsPreProcessed") or texture.get("m_MipCount") != 1:
        raise ValueError("expected one native preprocessed mip")
    if texture.get("m_ImageCount", 1) != 1 or texture.get("m_TextureDimension", 2) != 2:
        raise ValueError("expected a single 2D texture")

    blob = bytes(texture.get("m_PlatformBlob") or ())
    if len(blob) < 12:
        raise ValueError("platform blob is missing or truncated")
    exponent = int.from_bytes(blob[8:12], "little")
    if not 1 <= exponent <= 5:
        raise ValueError("unsupported block height in platform blob")
    gobs = 1 << exponent
    width, height = texture["m_Width"], texture["m_Height"]
    if width <= 0 or height <= 0 or width % 64 or height % (8 * gobs):
        raise ValueError("texture dimensions require unsupported GOB padding")
    if len(top_down_alpha) != width * height or expected_stream_size != width * height:
        raise ValueError("alpha plane or native stream extent has unexpected size")

    # Each GOB covers 64 bytes x 8 rows, stored in 16-byte segments.
    gob_map = tuple((((v >> 3) & 2) | ((v >> 1) & 1), ((v >> 1) & 6) | (v & 1)) for v in range(32))
    src = memoryview(top_down_alpha)
    result = bytearray(expected_stream_size)
    dst = memoryview(result)
    cursor = 0
    for block_y in range(0, height, 8 * gobs):
        for x in range(0, width, 64):
            for gob_y in range(block_y, block_y + 8 * gobs, 8):
                for gx, gy in gob_map:
                    # Native rows are bottom-up; the supplied image is top-down.
                    start = (height - 1 - gob_y - gy) * width + x + 16 * gx
                    dst[cursor:cursor + 16] = src[start:start + 16]
                    cursor += 16
    return bytes(result)
