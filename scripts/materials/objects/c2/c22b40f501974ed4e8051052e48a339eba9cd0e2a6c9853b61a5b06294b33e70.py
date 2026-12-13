"""Execute the original ARM64 linear texture stride path with a stub NVN setter."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2d6f900037 as _ptp_config
from functools import lru_cache
import json
from pathlib import Path
import struct
import sys
TASK = Path(__file__).resolve().parent
PREVIOUS = TASK.parent / _ptp_config.value('input_315e268420')
sys.path[:0] = [str(PREVIOUS / 'pydeps'), str(TASK.parent / 'tools')]
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X19
from unicorn.arm64_const import UC_ARM64_REG_X20, UC_ARM64_REG_X21, UC_ARM64_REG_X22
from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_PC
from audit_yamiiro import pak
FLAT = (PREVIOUS / 'main.flat').read_bytes()

@lru_cache(maxsize=None)
def native_stride(width):
    uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    uc.mem_map(0, 4194304)
    uc.mem_write(0, FLAT)
    info, builder, stack, setter = (5242880, 5308416, 5373952, 5439488)
    for address in (info, builder, stack, setter):
        uc.mem_map(address, 4096)
    got_pointer = struct.unpack_from('<Q', FLAT, 3684360)[0]
    assert got_pointer == 555345976
    assert FLAT[3293615:3293615 + len(b'nvnTextureBuilderSetStride')] == b'nvnTextureBuilderSetStride'
    uc.mem_map(got_pointer & ~4095, 4096)
    uc.mem_write(got_pointer, struct.pack('<Q', setter))
    uc.mem_write(setter, struct.pack('<I', 3596551104))
    uc.mem_write(info + 12, struct.pack('<I', 513))
    uc.mem_write(info + 20, struct.pack('<I', width))
    uc.reg_write(UC_ARM64_REG_X19, builder)
    uc.reg_write(UC_ARM64_REG_X20, info)
    uc.reg_write(UC_ARM64_REG_X21, 4)
    uc.reg_write(UC_ARM64_REG_X22, 0)
    uc.reg_write(UC_ARM64_REG_SP, stack + 2048)
    calls = []

    def code_hook(machine, address, size, data):
        if address == setter:
            calls.append({'builder': machine.reg_read(UC_ARM64_REG_X0), 'stride': machine.reg_read(UC_ARM64_REG_X1)})
    uc.hook_add(UC_HOOK_CODE, code_hook)
    uc.emu_start(3207364, 3207456, count=300)
    assert uc.reg_read(UC_ARM64_REG_PC) == 3207456
    assert len(calls) == 1 and calls[0]['builder'] == builder
    result = calls[0]['stride']
    assert result == width + 31 & ~31
    return result

def inspect(root):
    rows = []
    for path in sorted(root.glob('FONT_*.PAK')):
        if path.name == 'FONT__INFO.PAK':
            continue
        raw = path.read_bytes()
        directory = pak(raw)
        for name, (start, length) in zip(directory['names'], directory['entries']):
            data = raw[start:start + length]
            assert data[:4] == b'CZ2\x00' and data[12] == 8 and (data[13] == 0)
            width, height = struct.unpack_from('<HH', data, 8)
            stride = native_stride(width)
            required_last_pixel_end = (height - 1) * stride + width
            packed_pixel_bytes = width * height
            padded_width = width + 63 & ~63
            assert native_stride(padded_width) == padded_width
            rows.append({'pak': path.name, 'member': name, 'width': width, 'height': height, 'native_row_stride': stride, 'cz2_pixel_bytes': packed_pixel_bytes, 'last_row_read_end': required_last_pixel_end, 'nominal_last_row_read_excess': required_last_pixel_end - packed_pixel_bytes, 'tight_rows_match_native_stride': stride == width, 'candidate_padded_width': padded_width})
    return rows

def main():
    old = inspect(PREVIOUS / 'baseline/atmosphere/contents/010024F024250000/romfs/font_switch_1920')
    new = inspect(PREVIOUS / 'repair_black_screen_20261205/final_zip_readback_v1_1_1_notice_fix' / 'atmosphere/contents/010024F024250000/romfs/font_switch_1920')
    assert len(old) == len(new) == 65
    assert all((row['tight_rows_match_native_stride'] for row in old))
    failed = [row for row in new if not row['tight_rows_match_native_stride']]
    assert len(failed) == 45 and all((row['nominal_last_row_read_excess'] > 0 for row in failed))
    proof = {'original_main_flat_sha256': __import__('hashlib').sha256(FLAT).hexdigest(), 'original_arm64_range': [3207364, 3207456], 'row_bytes_helper': 3184752, 'nvn_set_stride_symbol': 'nvnTextureBuilderSetStride', 'nvn_set_stride_request': 3195196, 'nvn_set_stride_pointer_store': 3195232, 'descriptor_format': '0x201 eight-bit palette indices', 'descriptor_mode': 1, 'observed_stride_formula': 'align_up(width, 32) bytes for this descriptor', 'allocator_evidence': '0xd3720 sums CZ2 decoded lengths; 0x210e88 stores decoded byte count; 0x22f8a0 adds only palette bytes before allocation', 'scope': 'Isolated CPU evidence proves a tight-row/native-stride mismatch, not final runtime acceptance or exact GPU fault behavior.', 'old_mismatches': 0, 'v1_1_1_mismatches': len(failed), 'largest_nominal_last_row_excess': max((row['nominal_last_row_read_excess'] for row in failed)), 'runtime_tested': False, 'old_atlases': old, 'new_atlases': new}
    (TASK / 'native_texture_stride_proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in proof.items() if key not in ('old_atlases', 'new_atlases')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
