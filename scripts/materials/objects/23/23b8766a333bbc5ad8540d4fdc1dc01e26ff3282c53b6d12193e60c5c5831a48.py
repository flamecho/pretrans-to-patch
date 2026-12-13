"""Read the unmodified game's SJIS-to-font mapping and check it in native emulation."""
import _ptp_source_config_b1c821ee4a as _ptp_config
from pathlib import Path
import struct
NATIVE = b''
RANGES = []
SECOND = []
SECOND_MAP = {}

def configure(work):
    global NATIVE, RANGES, SECOND, SECOND_MAP
    NATIVE = (Path(work) / 'main.flat').read_bytes()
    RANGES = [struct.unpack_from('<HHH', NATIVE, 545400 + i * 6) for i in range(23)]
    SECOND = []
    for offset in range(545544, len(NATIVE), 2):
        value = struct.unpack_from('<H', NATIVE, offset)[0]
        if not value:
            break
        SECOND.append(value)
    SECOND_MAP = {code: 3776 + i for i, code in enumerate(SECOND)}

def glyph_index(code):
    if code < 256:
        if code < 128:
            return max(0, code - 32)
        if code <= 223:
            return code - 64
        return None
    if code >= 39028:
        return SECOND_MAP.get(code)
    if code >> 8 > 136:
        adjusted = code - (1 if code & 128 else 0)
        high = 16742144 + (adjusted & 65535) >> 8
        return high * 188 + (adjusted & 255) + 841 & 65535
    for start, end, index in RANGES[:20]:
        if start <= code <= end:
            return code - start + index
    return None

def glyph_box(index):
    x = ((index & 15) + (index >> 10) * 16) * 50
    y = (index >> 4 & 63) * 50
    return (x, y, x + 50, y + 50)

def verify():
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_LR
    emulator = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    emulator.mem_map(0, 1048576)
    emulator.mem_write(0, NATIVE)
    emulator.reg_write(UC_ARM64_REG_LR, 589824)
    codes = set(SECOND)
    for start, end, _ in RANGES:
        codes.update(range(start, end + 1))
    checked = 0
    for code in sorted(codes):
        try:
            code.to_bytes(2, 'big').decode('cp932')
        except UnicodeError:
            continue
        emulator.reg_write(UC_ARM64_REG_X0, code)
        emulator.emu_start(399696, 589824, count=50000)
        native_index = emulator.reg_read(UC_ARM64_REG_X0) & 65535
        index = glyph_index(code)
        assert native_index == (index or 0), (hex(code), native_index, index)
        if index:
            assert glyph_box(index)[2] <= 5600 and glyph_box(index)[3] <= 3200
        checked += 1
    print('font_mapping_verified', checked, 'second_level', len(SECOND), 'last_index', max(SECOND_MAP.values()))
if __name__ == '__main__':
    import sys
    configure(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / _ptp_config.value('input_40385f64b1'))
    verify()
