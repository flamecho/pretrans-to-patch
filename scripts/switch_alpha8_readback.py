"""Read the proven aligned, single-mip Unity Switch Alpha8 block layout."""


def decode_alpha8(data: bytes, texture: dict, platform: int) -> bytes:
    """Return top-down alpha bytes from one complete, original stream extent.

    Uses direct Tegra byte addresses, independent of the encoder's GOB walk.
    The caller must resolve the stream path, offset and extent from readback.
    A short buffer is an error; fill a synthetic buffer explicitly when using
    this decoder to simulate truncation for diagnosis.
    """
    if int(platform) != 38 or texture.get("m_TextureFormat") != 1:
        raise ValueError("expected Unity Switch Alpha8")
    if (not texture.get("m_IsPreProcessed") or texture.get("m_MipCount") != 1
            or texture.get("m_ImageCount", 1) != 1 or texture.get("m_TextureDimension", 2) != 2):
        raise ValueError("expected one preprocessed 2D mip")
    blob = bytes(texture.get("m_PlatformBlob") or ())
    if len(blob) < 12:
        raise ValueError("platform blob is missing or truncated")
    exponent = int.from_bytes(blob[8:12], "little")
    if not 1 <= exponent <= 5:
        raise ValueError("unsupported block height")
    block_height = 8 << exponent
    width, height = texture["m_Width"], texture["m_Height"]
    if min(width, height) <= 0 or width % 64 or height % block_height or len(data) != width * height:
        raise ValueError("incomplete or unsupported Alpha8 extent")

    result = bytearray(len(data))
    source, destination = memoryview(data), memoryview(result)
    columns = [(x // 64) * block_height * 64 + (x % 64 // 32) * 256 + (x % 32 // 16) * 32
               for x in range(0, width, 16)]
    for y in range(height):
        row = (y // block_height) * block_height * width
        row += (y % block_height // 8) * 512 + (y % 8 // 2) * 64 + (y % 2) * 16
        dst = (height - 1 - y) * width
        for column in columns:
            start = row + column
            destination[dst:dst + 16] = source[start:start + 16]
            dst += 16
    return bytes(result)
