"""Native FNT initialization, bucket lookup and signed advance readback."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from hyakki_intake import WORK, REPORT, save_json, progress, sha256
from hyakki_native_cpu import NativeCPU
import hyakki_font_preview as fonts

def main():
    proofs = []
    for path in sorted((WORK / 'build/font_members').glob('*/*.fnt')):
        blob = path.read_bytes()
        parsed = fonts.read_fnt(blob)
        cpu = NativeCPU()
        raw = cpu.alloc(len(blob))
        cpu.uc.mem_write(raw, blob)
        obj = cpu.alloc(96)
        cpu.call(71280, obj)
        assert cpu.call(71424, obj, raw) == 1
        for cp, glyph in parsed['glyphs'].items():
            pointer = cpu.call(71548, obj, cp)
            assert raw <= pointer <= raw + len(blob) - 10, (path.name, hex(cp))
            record = bytes(cpu.uc.mem_read(pointer, 10))
            assert int.from_bytes(record[:2], 'little') == cp
            assert int.from_bytes(record[2:3], 'little', signed=True) == glyph['advance']
            if cp >= 32:
                advance = cpu.call(70848, obj, cp)
                assert advance == glyph['advance'], (path.name, hex(cp), advance, glyph['advance'])
        assert cpu.call(71548, obj, 65535) == 0
        proofs.append({'file': path.name, 'sha256': sha256(blob), 'glyph_count': len(parsed['glyphs']), 'native_initialization_bucket_lookup_and_advance_exact': True})
        print('Native FNT', path.name, len(parsed['glyphs']), flush=True)
    save_json(REPORT / 'native_font_cpu_proof.json', {'fonts': proofs, 'runtime_tested': False})
    progress('18份完整FNT均经原生初始化、每字分桶查找和步进读取核验；全部字形索引与signed指标精确吻合，缺失负例返回0。')
if __name__ == '__main__':
    main()
