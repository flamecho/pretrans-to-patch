"""Probe current program's complete native 32x32 glyph-cache path, without GPU."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import struct
from pathlib import Path
from hyakki_intake import WORK, REPORT, progress, save_json, sha256
from hyakki_native_cpu import NativeCPU
import hyakki_font_preview as codec
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_T0, UC_MIPS_REG_V0, UC_MIPS_REG_RA, UC_MIPS_REG_PC

def main():
    image = (WORK / 'build/translated_EBOOT.elf').read_bytes()[192:]
    path = next((WORK / 'build_v0_1_2/font_members').glob('*/font14a.fnt'))
    blob = path.read_bytes()
    parsed = codec.read_fnt(blob)
    cpu = NativeCPU(image)
    engine = cpu.alloc(139264)
    settings = cpu.alloc(128)
    obj = cpu.alloc(256)
    raw = cpu.alloc(len(blob))
    cpu.uc.mem_write(raw, blob)
    cpu.call(71280, obj)
    assert cpu.call(71424, obj, raw) == 1
    cpu.write_word(engine + 135528, settings)
    cpu.write_word(engine + 135232, obj)
    cpu.write_word(settings + 8, 4294967295)
    cpu.write_word(settings + 28, 3)
    cpu.write_word(settings + 32, 1065353216)
    wrapper = cpu.alloc(16)
    cpu.write_word(wrapper, engine)
    cpu.call(70360, wrapper)
    vertices = cpu.alloc(256)
    uploads = []

    def hook(uc, address, size, data):
        args = [uc.reg_read(r) for r in (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_T0)]
        if address == 1148844:
            uc.mem_write(args[0], bytes([args[1] & 255]) * args[2])
        elif address == 1067360:
            uploads.append({'pointer': args[3], 'bytes': bytes(uc.mem_read(args[3], 512))})
        uc.reg_write(UC_MIPS_REG_V0, 0)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    for addr in (1148844, 1148436, 1067360, 1064248):
        cpu.uc.hook_add(UC_HOOK_CODE, hook, begin=addr, end=addr)
    text = '走出房间，前往用餐室进食。醒来后的第一餐不是早餐，而是晚餐。'
    results = []
    for char in text + text:
        count = len(uploads)
        result = cpu.call(1102040, engine, 0, 0, ord(char), vertices)
        assert len(uploads) == count + 1, (char, 'No actual cache upload')
        actual = uploads[-1]['bytes']
        glyph = parsed['glyphs'][ord(char)]
        expected = bytearray(512)
        for y in range(glyph['height']):
            for x in range(glyph['width']):
                index = y * glyph['width'] + x
                value = glyph['payload'][index // 2]
                value = value >> 4 if index % 2 == 0 else value & 15
                dx, dy = (glyph['left'] + x, glyph['top'] + y)
                assert 0 <= dx < 32 and 0 <= dy < 32
                at, shift = (dy * 16 + dx // 2, (dx & 1) * 4)
                expected[at] = expected[at] & ~(15 << shift) | value << shift
        assert actual == expected, (char, [(i, a, b) for i, (a, b) in enumerate(zip(actual, expected)) if a != b][:10])
        assert result == glyph['advance']
        results.append({'char': char, 'cp': f'U+{ord(char):04X}', 'native_texture_upload_sha256': sha256(actual), 'advance': result})
        print(f'PASS cache {ord(char):04X}', flush=True)
    save_json(REPORT / 'native_full_glyph_cache_probe_v0.1.3.json', {'status': 'PASS', 'font': str(path), 'font_sha256': sha256(blob), 'native_cache_function': '0x10D0D8', 'texture': '32x32 T4 / 16 bytes stride', 'cold_and_warm_calls': results, 'display_gpu_not_executed': True, 'runtime_tested_by_builder': False})
    progress('截图整句已经原生32×32字形缓存链路CPU执行；冷/热缓存上传512字节纹理均与正式字库逐像素一致，异常继续追查资源解压和实际消费。')
if __name__ == '__main__':
    main()
