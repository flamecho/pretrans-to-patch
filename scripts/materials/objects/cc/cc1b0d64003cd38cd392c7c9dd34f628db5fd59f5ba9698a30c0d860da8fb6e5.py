"""Original CPU font readers on restored glyphs. No game or GPU execution."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from context import *
from native_core import NativeCore
from unicorn.arm64_const import UC_ARM64_REG_X0

def main():
    names = ('sysfont', 'advfont', 'font_Normal')
    fonts = {name: (TASK / 'fonts_final' / (name + '.ffu')).read_bytes() for name in names}
    required = json.loads((TASK / 'required_characters.json').read_text('utf-8'))
    core = NativeCore(fonts)
    output = core.arena + 1310720
    proofs = []
    for index, name in enumerate(names):
        font = read_font(fonts[name])
        values = []
        for char in required:
            core.cpu.mem_write(output, bytes(8))
            result = core.invoke(1227408, [core.font_states[index], utf8key(char), output, output + 4])
            sizes = list(struct.unpack('<2I', core.cpu.mem_read(output, 8)))
            expected = font['glyphs'][font['mapping'][utf8key(char)]]
            assert result == 1 and sizes == [expected['width'], expected['height']], (name, char, result, sizes)
            values.append([char, *sizes])
        proofs.append({'font': name, 'sha256': sha(fonts[name]), 'checked': len(values), 'lookup_sizes_digest': sha(json.dumps(values, ensure_ascii=False).encode()), 'actual_native_reader_all_required_characters_passed': True})
        record(f'原程序隔离CPU字形查找完成：{name}全部{len(required)}字的映射和尺寸一致。')
    sample = '少女王子物語夢愛希望'
    placement = core.render(sample, index=1, size=35, spacing=-10, line_spacing=0)
    font = read_font(fonts['advfont'])
    for char, value in zip(sample, placement['glyphs'], strict=True):
        glyph = font['glyphs'][font['mapping'][utf8key(char)]]
        assert abs(value['right'] - value['left'] - glyph['width'] * 35 / glyph['height']) < 0.001
    result = {'font_source': str(FONT_SOURCE), 'fonts': proofs, 'placement_sample': placement, 'original_program_sha256': sha((BASE / 'main.flat').read_bytes()), 'runtime_tested': False, 'game_os_gpu_executed': False}
    save('native_font_readback.json', result)
    dump('原字库原生CPU核验.json', result, REPORT_DIR)
    print(json.dumps({'fonts': proofs, 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
