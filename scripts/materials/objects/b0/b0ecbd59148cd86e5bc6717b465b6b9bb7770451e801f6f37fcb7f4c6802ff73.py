"""Exercise exact ARM64 font and prepared-text consumers without launching a game."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import argparse
import struct
import time
from project import *
from bws_ffu_font import read_uf, utf8key
from verify_beasts_wrap import BeastsRenderer, check_long_page
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_LR, UC_ARM64_REG_PC, UC_ARM64_REG_SP
NAMES = {1: '自定义五字名', 2: '自定昵称'}

def expanded(text):
    return re.sub('#Name\\[([12])\\]', lambda m: NAMES[int(m[1])], text)

def font_check(image, blobs, output):
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(0, len(image) + 65535 & ~65535)
    cpu.mem_write(0, image)
    arena = 1073741824
    cpu.mem_map(arena, 50331648)
    sample = arena + 1048576
    raw = arena + 2097152
    stop = arena + 589824

    def invoke(address, *args):
        for reg, value in zip((UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3), args):
            cpu.reg_write(reg, value)
        cpu.reg_write(UC_ARM64_REG_SP, arena + 524288)
        cpu.reg_write(UC_ARM64_REG_LR, stop)
        cpu.emu_start(address, stop, count=300000)
        assert cpu.reg_read(UC_ARM64_REG_PC) == stop
        return cpu.reg_read(UC_ARM64_REG_X0)
    required = load(WORK / 'text/required_characters.json')['characters']
    results = {}
    decode = font_helper('indexed_uf').decode_glyph
    for name, blob in blobs.items():
        font = read_uf(blob)
        preview = read_uf((WORK / 'font_preview_v2' / name).read_bytes())
        assert sha(blob) == load((WORK / 'fonts_full' / name).with_suffix('.proof.json'))['sha256']
        assert not load((WORK / 'fonts_full' / name).with_suffix('.failures.json'))
        for char in '天地世界王子公主人心':
            assert font.glyphs[font.mapping[utf8key(char)]] == preview.glyphs[preview.mapping[utf8key(char)]]
        cpu.mem_write(arena, bytes(147456))
        cpu.mem_write(raw, blob)
        assert invoke(1331536, arena, raw) == 0
        blank = []
        for char in required:
            code = char.encode()
            cpu.mem_write(sample, code.ljust(16, b'\x00') + bytes(16))
            assert invoke(1334428, arena, sample, sample + 16) == 0
            key, length = struct.unpack('<II', cpu.mem_read(sample + 16, 8))
            assert (key, length) == (utf8key(char), len(code))
            assert invoke(1337440, arena, key, sample + 24, sample + 28) == 1, (name, char)
            assert struct.unpack('<II', cpu.mem_read(sample + 24, 8)) == font.glyphs[font.mapping[key]][:2]
            if not char.isspace() and decode(blob, char).getchannel('A').getextrema()[1] == 0:
                blank.append(char)
        assert not blank, (name, blank)
        results[name] = {'characters': len(required), 'sha256': sha(blob), 'approved_sample_records': 10, 'native_loader_and_lookup': True, 'nonblank_visible_glyphs': True, 'transparent_index': font.prefix[3]}
        progress(f'{name}完整字库已通过本作原生读取和逐字查找：{len(required)}字符，批准十字记录一致，非空字形与透明索引已核验。')
    save(output / 'font_native_proof.json', {'fonts': results, 'runtime_tested': False})

def native_rows(result, font):
    rows = []
    for g in result['placements']:
        w, h, _ = font.glyphs[font.mapping[utf8key(g['char'])]]
        scale = (g['right'] - g['left']) / w
        top = g['y'] - h * scale / 2
        if not rows or abs(top - rows[-1]['top']) > 0.02:
            rows.append({'top': top, 'text': '', 'right': 0, 'bottom': 0})
        rows[-1]['text'] += g['char']
        rows[-1]['right'] = max(rows[-1]['right'], g['right'])
        rows[-1]['bottom'] = max(rows[-1]['bottom'], top + h * scale)
    return rows

def layout_check(image, blobs, output):
    from layout_text import Planner, display_text, CLOSE, OPEN
    measure = Planner()
    renderer = BeastsRenderer(image, [blobs[n] for n in ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')])
    fonts = {n: read_uf(b) for n, b in blobs.items()}
    plans = load(WORK / 'layout/applied_pages.json')
    stats = Counter()
    last = time.monotonic()
    fixtures = []
    failures = []
    for index, row in enumerate(plans):
        raw = '#n'.join((p for p in row['field_texts'] if p))
        text = expanded(raw)
        wrapped = expanded(row['wrapped'])
        font = row['font']
        font_index = 1 if font == 'advfont.ffu' else 2
        result = renderer.render(text, font_index=font_index, font_size=32, spacing=-3, line_spacing=-4, padding=156, call_site=272132)
        lines = native_rows(result, fonts[font])
        expected = [CONTROL.sub('', p) for p in wrapped.split('#n')]
        try:
            assert [l['text'] for l in lines] == expected, (expected, lines)
            assert len(lines) <= 4
            assert all((l['right'] <= 616.02 for l in lines))
            assert not lines or max((l['bottom'] for l in lines)) <= 142.02
            for left, right in zip(lines, lines[1:]):
                assert left['text'][-1] not in OPEN and right['text'][0] not in CLOSE
            local_scale = 1
            for part, line in zip(wrapped.split('#n'), lines):
                predicted = measure.width(part, font, size=32, scale_start=local_scale)
                assert abs(predicted - line['right']) < 0.03, (predicted, line)
                marks = re.findall('#Scale\\[([^]]+)\\]', part)
                if marks:
                    local_scale = float(marks[-1])
        except AssertionError as error:
            failures.append({'row': row, 'actual': lines, 'error': str(error)})
            save(output / 'layout_failures.json', failures)
            raise
        stats['pages'] += 1
        stats['rows_' + str(len(lines))] += 1
        special = '#Name[' in raw or '#Scale[' in raw or len(lines) == 4 or (index % 250 == 0)
        if special:
            for site in (254656, 162124):
                other = renderer.render('#Color[3]' + text, font_index=font_index, font_size=32, spacing=-3, line_spacing=-4, padding=156, call_site=site)
                actual = native_rows(other, fonts[font])
                assert actual == lines, (row, hex(site), lines, actual)
                stats['additional_surface_cases'] += 1
            if len(lines) == 4:
                for site in (272132, 254656):
                    fixture = check_long_page(renderer, text, site, font_index=font_index, font_size=32, spacing=-3, line_spacing=-4, padding=156)
                    if len(fixtures) < 20:
                        fixtures.append(fixture)
            if '#Name[' in raw:
                from beasts_variants import FULL, NICK
                default = raw.replace('#Name[1]', FULL).replace('#Name[2]', NICK)
                expected_default = [CONTROL.sub('', p.replace('#Name[1]', FULL).replace('#Name[2]', NICK)) for p in row['wrapped'].split('#n')]
                output_default = renderer.render(default, call_site=272132, font_index=font_index, font_size=32, spacing=-3, line_spacing=-4, padding=156)
                default_lines = native_rows(output_default, fonts[font])
                assert [l['text'] for l in default_lines] == expected_default
                assert all((l['right'] <= 616.02 for l in default_lines))
                stats['default_name_cases'] += 1
            stats['special_pages'] += 1
        if index % 1000 == 0:
            print('native pages', index, '/', len(plans), flush=True)
        if time.monotonic() - last > 140:
            progress(f'完整剧情原生CPU排版核验 {index + 1}/{len(plans)}：保留标记输入，验证显式软换行、最长姓名和4行高度。未启动游戏。')
            last = time.monotonic()
    negative = []
    for site in (272132, 254656, 162124):
        for font, index in (('advfont.ffu', 1), ('advfont2.ffu', 2)):
            z = renderer.render('~BP~' + '中' * 80, call_site=site, font_index=index, font_size=32, spacing=-3, padding=156)
            actual = native_rows(z, fonts[font])
            assert len(actual) == 1 and actual[0]['right'] > 2000
            negative.append({'site': hex(site), 'font': font, 'width': actual[0]['right'], 'auto_wrap': False})
    save(output / 'layout_native_proof.json', {'counts': dict(stats), 'height_fixtures': fixtures, 'auto_wrap_negative_controls': negative, 'complete_marked_input': True, 'full_corpus_native_body': True, 'runtime_tested': False})
    progress(f"全量原生CPU排版验证通过：{stats['pages']}组正文，另{stats['additional_surface_cases']}组回看/全屏检查；显式软换行有效，额外自动折行关闭。")

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--fonts-only', action='store_true')
    p.add_argument('--layout-only', action='store_true')
    p.add_argument('--readback', action='store_true')
    a = p.parse_args()
    output = WORK / ('final_native' if a.readback else 'candidate/native_verification')
    output.mkdir(parents=True, exist_ok=True)
    image = (WORK / 'native_v101/main.patched.flat').read_bytes()
    blobs = {n: (WORK / 'fonts_full' / n).read_bytes() for n in ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')}
    if a.readback:
        from build_bws_patch import CPK
        from verify_release import restore_ips
        image = restore_ips((WORK / 'main.flat').read_bytes(), (WORK / 'readback' / f'{BUILD_ID}.ips').read_bytes())
        archive = CPK(str(WORK / 'readback/SYSTEM.CPK'))
        try:
            blobs = {Path(e['name']).name: archive.raw(e) for e in archive.entries if e['name'].startswith('WINDOW/FONT/')}
        finally:
            archive.f.close()
    if not a.layout_only:
        font_check(image, blobs, output)
    if not a.fonts_only:
        layout_check(image, blobs, output)
if __name__ == '__main__':
    main()
