"""Replay the captured GHP full-screen scene and both native paragraph placement paths."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
from pathlib import Path
import struct
import zipfile
from unicorn import UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_S0, UC_ARM64_REG_S1, UC_ARM64_REG_SP, UC_ARM64_REG_W28, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X3, UC_ARM64_REG_X9, UC_ARM64_REG_X19, UC_ARM64_REG_X20, UC_ARM64_REG_X21, UC_ARM64_REG_X22, UC_ARM64_REG_X29
from ghp_native_renderer import Renderer, WORK
import verify_ghp_repair as verifier
OUT = WORK / 'repair_v0.2.4'
PREVIOUS = WORK / 'repair_v0.2.3'
NOVEL = dict(call_site=199796, font_size=41, spacing=-13, line_spacing=-20)
FIELDS = (217908, 218196, 218520)

def scalar(cpu, register):
    return struct.unpack('<f', struct.pack('<I', cpu.reg_read(register)))[0]

def bounds(renderer):
    return struct.unpack('<4f', renderer.cpu.mem_read(renderer.object + 104, 16))

def close(actual, expected):
    assert abs(actual - expected) < 0.002, (actual, expected)

class NovelFixture(Renderer):

    def __init__(self, image, fonts):
        super().__init__(image, fonts)
        self.parent = self.arena + 1179648
        self.entry = self.parent + 8192
        self.novel = self.parent + 12288
        self.context = self.parent + 16384
        self.stack_base = self.stack - 4096
        self.positions = []
        self.extents = []
        self.cpu.mem_write(3135264, struct.pack('<Q', self.context))
        self.cpu.mem_write(self.novel + 56, struct.pack('<Q', self.object))
        for entry in (1581808, 198128, 198208, 823968, 203104):
            self.cpu.hook_add(UC_HOOK_CODE, self.external, begin=entry, end=entry)

    def external(self, cpu, address, size, data):
        if address == 1581808:
            cpu.reg_write(UC_ARM64_REG_X0, cpu.reg_read(UC_ARM64_REG_X1))
        elif address in (198128, 198208):
            target = self.positions if address == 198128 else self.extents
            target.append(scalar(cpu, UC_ARM64_REG_S1))
        elif address == 823968:
            raw = self.cstring(cpu.reg_read(UC_ARM64_REG_X3))
            cpu.mem_write(cpu.reg_read(UC_ARM64_REG_X0), raw[:511] + b'\x00')
        elif address == 203104:
            cpu.reg_write(UC_ARM64_REG_S0, 0)
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))

    def submit(self, text):
        self.render('初始化', **{**NOVEL, 'call_site': 362636})
        self.cpu.mem_write(self.source, text.encode() + b'\x00')
        self.invoke(199632, [self.novel + 56, 0, self.source])
        copied, = struct.unpack('<Q', self.cpu.mem_read(self.object + 8, 8))
        return self.cstring(copied).decode()

    def live(self, marked_source, *, source_lines=1, native_pitch=32.0, gap=30.0, flags=0):
        cpu = self.cpu
        cpu.mem_write(self.parent, bytes(112))
        cpu.mem_write(self.parent + 56, struct.pack('<ff', native_pitch, 0))
        cpu.mem_write(self.parent + 64, struct.pack('<fB', gap, flags))
        cpu.mem_write(self.entry + 28, marked_source.encode() + b'\x00')
        cpu.mem_write(self.entry + 536, struct.pack('<I', source_lines))
        cpu.mem_write(self.stack_base + 280, struct.pack('<Q', self.entry))
        for register, value in ((UC_ARM64_REG_X9, self.entry), (UC_ARM64_REG_X19, self.novel), (UC_ARM64_REG_X20, self.parent), (UC_ARM64_REG_X29, self.stack_base + 256), (UC_ARM64_REG_SP, self.stack_base)):
            cpu.reg_write(register, value)
        cpu.emu_start(98168, 98368, count=100000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == 98368
        close(struct.unpack('<f', cpu.mem_read(self.parent + 100, 4))[0], self.extents[-1])
        return self.extents[-1]

    def restore(self, text, saved_position, saved_advance, correction=0, gap=30.0):
        cpu = self.cpu
        cpu.mem_write(self.parent, bytes(112))
        cpu.mem_write(self.parent + 64, struct.pack('<f', gap))
        cpu.mem_write(self.entry, text.encode() + b'\x00')
        cpu.mem_write(self.entry + 516, struct.pack('<3f', saved_position, 0, saved_advance))
        for register, value in ((UC_ARM64_REG_W28, struct.unpack('<I', struct.pack('<f', correction))[0]), (UC_ARM64_REG_X19, self.parent), (UC_ARM64_REG_X21, self.novel), (UC_ARM64_REG_X22, self.entry), (UC_ARM64_REG_SP, self.stack_base)):
            cpu.reg_write(register, value)
        cpu.emu_start(203008, 203068, count=100000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == 203068
        close(struct.unpack('<f', cpu.mem_read(self.parent + 100, 4))[0], self.extents[-1])
        return (self.positions[-1], self.extents[-1], scalar(cpu, UC_ARM64_REG_W28))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=OUT)
    output = parser.parse_args().directory.resolve()
    summary = json.loads((output / 'build_summary.json').read_text('utf-8'))
    verifier.EXEFS_PREFIX = f"atmosphere/exefs_patches/GHP_zh_{summary['version'].replace('.', '')}/"
    with zipfile.ZipFile(summary['archive']) as archive:
        path = verifier.EXEFS_PREFIX + summary['native']['build_id'] + '.ips'
        image, _ = verifier.ips_image(archive.read(path), path, summary['native'])
    fonts = {name: (output / 'fonts' / (name + '.ffu')).read_bytes() for name in ('advfont', 'sysfont')}
    before = NovelFixture((PREVIOUS / 'native/main.patched.flat').read_bytes(), fonts)
    after = NovelFixture(image, fonts)
    submission = NovelFixture(image, fonts)
    scene = {row['source_field']: row['text'] for row in json.loads((output / 'messages.json').read_text('utf-8')) if row['file'] == 'STORY_02/SCRIPT/210.DAT' and row['source_field'] in FIELDS}
    live = json.loads((PREVIOUS / 'overlap_live_capture.json').read_text('utf-8'))
    results = []
    old_origin = new_origin = correction = 0.0
    old_ranges = []
    new_ranges = []
    for field in FIELDS:
        text = scene[field]
        source = '#Color[3]~GH~' + text
        revised = '#Color[3]~GF~' + text if 'fd_layout' in summary else source
        previous = before.render(source, **NOVEL)
        current = after.render(revised, **NOVEL)
        native = next((row for row in live if row['field'] == str(field) and row['matched'] and (row['prefix'] == '#Color[3]')))
        assert len(previous['placements']) == len(native['glyphs'])
        for old_glyph, (char, x, y) in zip(previous['placements'], native['glyphs']):
            assert old_glyph['char'] == char
            close(old_glyph['x'], x)
            close(old_glyph['y'], y)
        assert ''.join((row['text'] for row in current['lines'])) == text
        assert all((row['right'] <= (878.02 if 'fd_layout' in summary else 809.02) for row in current['lines']))
        close(current['lines'][1]['y'] - current['lines'][0]['y'], 95 * 41 / 99)
        assert submission.submit(revised) == '#Color[3]' + text
        old_bounds, new_bounds = (bounds(before), bounds(after))
        old_advance = before.live(source)
        new_advance = after.live(revised)
        close(old_advance, 62.0)
        close(new_advance, new_bounds[3] + 40)
        restored_position, restored_advance, correction = after.restore(revised, old_origin, old_advance, correction)
        close(restored_position, new_origin)
        close(restored_advance, new_advance)
        unchanged_position, unchanged_advance, unchanged_delta = after.restore(revised, new_origin, new_advance)
        close(unchanged_position, new_origin)
        close(unchanged_advance, new_advance)
        close(unchanged_delta, 0)
        old_ranges.append((old_origin + old_bounds[1], old_origin + old_bounds[3]))
        new_ranges.append((new_origin + new_bounds[1], new_origin + new_bounds[3]))
        old_origin += old_advance
        new_origin += new_advance
        results.append(dict(field=field, lines=len(current['lines']), old_advance=old_advance, new_advance=new_advance, restored_origin=restored_position))
    assert old_ranges[2][0] < old_ranges[1][1]
    assert all((next_range[0] - prior[1] >= 39.99 for prior, next_range in zip(new_ranges, new_ranges[1:])))
    text = '~GH~首段'
    base = after.render(text, **NOVEL)
    basic_bottom = bounds(after)[3]
    for breaks in ('#n#n', '\n\n', '\r\n\r\n', '\\n\\n'):
        pair = after.render(text + breaks + '次段', **NOVEL)
        assert [row['text'] for row in pair['lines']] == ['首段', '次段']
        close(pair['lines'][1]['y'] - base['lines'][0]['y'], 2 * 95 * 41 / 99)
        after.render(text + breaks, **NOVEL)
        close(bounds(after)[3] - basic_bottom, 2 * 95 * 41 / 99)
    for prefix in ('#n#n', '\n\n', '#Color[3]#n#n'):
        prefixed = after.render(prefix + text, **NOVEL)
        assert prefixed['lines'][0]['text'] == '首段'
        close(prefixed['lines'][0]['y'] - base['lines'][0]['y'], 2 * 95 * 41 / 99)
    after.render(text, **NOVEL)
    for explicit in (0, 55):
        source = text + f'#NextSpace[{explicit}]'
        close(after.live(source), basic_bottom + explicit)
        close(after.restore(source, 0, 0)[1], basic_bottom + explicit)
    close(after.live(text, flags=2), basic_bottom)
    close(after.live(text, source_lines=5, gap=56), 216)
    for call in (362636, 302916):
        kwargs = dict(call_site=call, font_size=48, line_spacing=-4)
        old_result = before.render('~GH~' + '中文测试' * 15, **kwargs)
        new_result = after.render('~GH~' + '中文测试' * 15, **kwargs)
        assert [row['text'] for row in old_result['lines']] == [row['text'] for row in new_result['lines']]
        close(new_result['lines'][1]['y'] - old_result['lines'][1]['y'], 16 * 48 / 99)
        assert before.render('系统文字#n系统文字', **kwargs) == after.render('系统文字#n系统文字', **kwargs)
    report = dict(status='native_vertical_layout_pass', version=summary['version'], archive_sha256=summary['archive_sha256'], live_glyphs_match_original=True, previous_eden_screenshot='.screenshots/GHP_20261123_141539_eden.png', scene=results, old_ranges=old_ranges, new_ranges=new_ranges, explicit_empty_lines_preserved=True, old_and_new_save_layouts_checked=True, runtime_tested=False)
    (output / 'vertical_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
