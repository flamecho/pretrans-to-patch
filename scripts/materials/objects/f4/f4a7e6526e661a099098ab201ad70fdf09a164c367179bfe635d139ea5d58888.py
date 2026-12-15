"""Build the BWS font, dialogue-layout, nameplate and system-text repair."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import zipfile
from fontTools.ttLib import TTFont
from PIL import ImageFont, Image, ImageDraw
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_LR, UC_ARM64_REG_SP
from bws_ffu_font import UF, read_uf, write_uf, utf8key, glyph
from bws_stcm_rewrite import translated_text, NAME, NAME_EXCEPTIONS
from bws_repair_stcm import literals, rewrite as rewrite_script
from bws_display_translations import NAMES, nameplate, SYSTEM, NAME_ENTRY, GAME, OPTION, SWITCH_TEXT, INIT_DISPLAY, NOTICE
from prepare_bws_translation import translation_table, norm, script_groups, CPK, bws
from build_bws_patch import repack
from gstl_native import read as read_gstl, rewrite as rewrite_gstl
from bws_gbnl import read as read_gbnl, rewrite as rewrite_gbnl
from repair_ffu_headers import verify_native
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_a76f2abaaa')
OUT = WORK / 'repair_v0.2.0'
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
TID = '010049A022BA0000'
JP = re.compile('[\\u3040-\\u30ff]')
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
WIDTH = 1560
FONT_HEIGHT = 56
SPACING = 5
CLOSE = set('，。！？；：、」』）》】）…,.!?;:)]}”’')
OPEN = set('「『（《【({[“‘')

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def save(name, data):
    path = OUT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def checkpoint(text):
    with Path(_ptp_config.value('input_262805013d')).open('a', encoding='utf-8') as f:
        f.write('\n- ' + datetime.now().astimezone().isoformat(timespec='seconds') + '：' + text + '\n')

def choose(exact, normalized, source, fallback):
    matches = exact.get(source, set()) or normalized.get(norm(source), set())
    if len(matches) == 1:
        winner = next(iter(matches))
        if not JP.search(winner) and sorted(MACRO.findall(winner)) == sorted(MACRO.findall(source)):
            return (winner, 'NS SQLite rengong')
    return (fallback, '上下文补译；姓名沿用 NS 人工译文')

def native_font_proof(blob, chars):
    font = read_uf(blob)
    result = verify_native(WORK, blob, 'bws')
    native = (WORK / 'main.flat').read_bytes()
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(0, len(native) + 65535 & ~65535)
    cpu.mem_write(0, native)
    base, state, scratch = (268435456, 536870912, 805306368)
    cpu.mem_map(base, len(blob) + 65535 & ~65535)
    cpu.mem_write(base, blob)
    cpu.mem_map(state, 262144)
    cpu.mem_map(scratch, 65536)
    cpu.reg_write(UC_ARM64_REG_X0, state)
    cpu.reg_write(UC_ARM64_REG_X1, base)
    cpu.reg_write(UC_ARM64_REG_SP, scratch + 61440)
    cpu.reg_write(UC_ARM64_REG_LR, scratch)
    cpu.emu_start(1419632, scratch, count=2000000)
    assert cpu.reg_read(UC_ARM64_REG_X0) == 0
    assert cpu.mem_read(state + 8, 1) == b'\x01'
    for char in sorted(chars):
        cpu.mem_write(scratch + 4096, char.encode('utf-8') + b'\x00' * 8)
        cpu.reg_write(UC_ARM64_REG_X0, state)
        cpu.reg_write(UC_ARM64_REG_X1, scratch + 4096)
        cpu.reg_write(UC_ARM64_REG_X2, scratch + 8192)
        cpu.reg_write(UC_ARM64_REG_LR, scratch)
        cpu.emu_start(1422460, scratch, count=1000)
        code, size = struct.unpack('<II', cpu.mem_read(scratch + 8192, 8))
        assert code == utf8key(char) and size == len(char.encode('utf-8'))
        cpu.reg_write(UC_ARM64_REG_X0, state)
        cpu.reg_write(UC_ARM64_REG_X1, code)
        cpu.reg_write(UC_ARM64_REG_X2, scratch + 8192)
        cpu.reg_write(UC_ARM64_REG_X3, scratch + 8196)
        cpu.reg_write(UC_ARM64_REG_LR, scratch)
        cpu.emu_start(1425744, scratch, count=20000)
        assert cpu.reg_read(UC_ARM64_REG_X0) == 1
        width, height = struct.unpack('<II', cpu.mem_read(scratch + 8192, 8))
        assert (width, height) == font.glyphs[font.mapping[code]][:2], repr(char)
    result.update(native_initializer='0x15A970', native_decoder='0x15B47C', native_glyph_size='0x15C150', required_native_decodes=len(chars))
    return result

def build_font(source, required, label):
    old = read_uf(source)
    assert write_uf(old) == source
    height = old.glyphs[0][1]
    size, baseline = {37: (31, 30), 45: (37, 36)}[height]
    face = ImageFont.truetype(str(FONT), size)
    with TTFont(FONT) as ft:
        cmap = ft.getBestCmap()
    output = UF(old.header, old.prefix, old.footer, list(old.glyphs), dict(old.mapping))
    by_index = {}
    for code, index in old.mapping.items():
        try:
            char = code.to_bytes((code.bit_length() + 7) // 8 or 1, 'big').decode('cp932' if label == 'sysfont' else 'utf-8')
        except UnicodeError:
            continue
        if len(char) == 1:
            by_index[index] = char
    counts = Counter()
    retained = []
    for index, char in by_index.items():
        if ord(char) in cmap:
            output.glyphs[index] = glyph(face, char, height, baseline, palette=old.prefix)
            counts['replaced_existing'] += 1
        else:
            retained.append(char)
        output.mapping.setdefault(utf8key(char), index)
    for char in sorted(required):
        assert ord(char) in cmap, ('WenKai missing required glyph', char)
        code = utf8key(char)
        rendered = glyph(face, char, height, baseline, palette=old.prefix)
        if code in output.mapping:
            output.glyphs[output.mapping[code]] = rendered
        else:
            output.mapping[code] = len(output.glyphs)
            output.glyphs.append(rendered)
            counts['added'] += 1
    header = bytearray(output.header)
    header[12] = 1
    output.header = bytes(header)
    packed = write_uf(output)
    assert read_uf(packed).glyphs == output.glyphs
    assert read_uf(packed).prefix == old.prefix
    assert all((utf8key(c) in output.mapping for c in required))
    proof = native_font_proof(packed, required)
    info = dict(counts, original_glyphs=len(old.glyphs), glyphs=len(output.glyphs), pixel_height=height, font_size=size, baseline=baseline, source_encoding='CP932' if label == 'sysfont' else 'UTF-8', output_encoding='UTF-8', required=len(required), original_special_marks_retained=sorted(set(retained)), palette_bytes=len(old.prefix), sha256=sha(packed), native=proof)
    return (packed, output, info)

def tokens(text):
    return re.findall('#[A-Za-z]+\\[[^\\]]*\\]|[\\s\\S]', text)

def text_width(text, font, name=NAMES['フィオナ']):
    value = text.replace(NAME, name)
    return sum(((font.glyphs[font.mapping[utf8key(c)]][0] + SPACING) * FONT_HEIGHT / 37 for c in MACRO.sub('', value) if ord(c) >= 32))

def wrap(text, font):
    ts = tokens(text)
    lines = []
    start = 0
    while start < len(ts):
        stop = start
        while stop < len(ts) and text_width(''.join(ts[start:stop + 1]), font) <= WIDTH + 1e-06:
            stop += 1
        assert stop > start, (text, ts[start])
        if stop < len(ts):
            while stop > start + 1 and (ts[stop] in CLOSE or ts[stop - 1] in OPEN):
                stop -= 1
        line = ''.join(ts[start:stop])
        assert text_width(line, font) <= WIDTH + 1e-06
        lines.append(line)
        start = stop
    assert ''.join(lines) == text
    return lines

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    checkpoint('BWS 开始重建 v0.2.0：两份字体、姓名/系统表及原生宽度重排；尚未交付、未启动游戏。')
    exact, normalized = translation_table(next(Path(_ptp_config.value('input_7c90196d8d')).glob('*BLACK WOLVES SAGA*.zip')))
    grouped = defaultdict(list)
    for line in (WORK / 'aligned_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        grouped[row['file']].append(row)
    supplements = []
    table_replacements = {}
    tables = {'strSystem.gstr': SYSTEM, 'strNameEntry.gstr': NAME_ENTRY, 'strGame.gstr': GAME, 'strOption.gstr': OPTION}
    for name, manual in tables.items():
        path = WORK / 'display_source/DATA.cpk/DATABASE' / name
        blob = path.read_bytes()
        source = read_gstl(blob)
        values = {}
        for row in source['rows']:
            jp, key = (row['value'], row['key'])
            if 'NG_WORD' in key:
                continue
            fallback = manual.get(key)
            if key.startswith('IDS_GAME_MAIN_CHARA_NAME_') and jp in NAMES:
                fallback = NAMES[jp]
            if fallback is None:
                assert not JP.search(jp), (name, key, jp)
                continue
            zh, origin = choose(exact, normalized, jp, fallback)
            assert sorted(MACRO.findall(jp)) == sorted(MACRO.findall(zh)), (name, key)
            values[key] = zh
            if jp != zh:
                supplements.append(dict(file='DATABASE/' + name, key=key, source=jp, translation=zh, origin=origin))
        rebuilt, changed = rewrite_gstl(blob, values)
        table_replacements['DATABASE/' + name] = rebuilt
    switch_file = WORK / 'display_source/DATA.cpk/DATABASE/dbSwitchTxt.gbin'
    original_switch = switch_file.read_bytes()
    values = {}
    for row in read_gbnl(original_switch)['values']:
        jp = row['text']
        if jp in SWITCH_TEXT:
            zh, origin = choose(exact, normalized, jp, SWITCH_TEXT[jp])
            values[row['row'], row['column']] = zh
            if jp != zh:
                supplements.append(dict(file='DATABASE/dbSwitchTxt.gbin', row=row['row'], column=row['column'], source=jp, translation=zh, origin=origin))
        else:
            assert not JP.search(jp), jp
    table_replacements['DATABASE/dbSwitchTxt.gbin'] = rewrite_gbnl(original_switch, values)
    script_edits = defaultdict(dict)
    nameplate_stats = Counter()
    names = json.loads((WORK / 'nameplate_inventory.json').read_text('utf-8'))
    name_map = {}
    for jp in names:
        fallback = nameplate(jp)
        zh, origin = choose(exact, normalized, jp, fallback)
        if jp != zh:
            name_map[jp] = zh
    active_scripts = set(grouped) | {'SCRIPT/0.DAT', 'SCRIPT_fd/0.DAT', 'SCRIPT_fd/1100.DAT'}
    for name in sorted(active_scripts):
        blob = (WORK / 'scripts' / name).read_bytes()
        for row in literals(blob):
            jp, op = (row['text'], row['op'])
            fallback = None
            role = None
            if op == 1212:
                fallback = name_map.get(jp, jp)
                role = 'nameplate'
            elif name.endswith('/0.DAT') and op in (1433, 1650, 1471) and (jp in NAMES):
                fallback = NAMES[jp]
                role = 'default_name' if jp == 'フィオナ' else 'registered_name'
            elif name.endswith('/0.DAT') and op == 1475 and (jp in INIT_DISPLAY):
                fallback = INIT_DISPLAY[jp]
                role = 'music_and_scene_caption'
            elif name.endswith('/1100.DAT') and op == 1210 and (jp in NOTICE):
                fallback = NOTICE[jp]
                role = 'unlock_notice'
            if fallback is not None and fallback != jp:
                zh, origin = choose(exact, normalized, jp, fallback)
                assert sorted(MACRO.findall(jp)) == sorted(MACRO.findall(zh)), (name, jp, zh)
                script_edits[name][row['pos']] = (jp, zh)
                supplements.append(dict(file=name, offset=row['pos'], role=role, source=jp, translation=zh, origin=origin))
                nameplate_stats[role] += 1
    required = set()

    def add_chars(text):
        required.update((c for c in MACRO.sub('', text) if ord(c) >= 32))
    for rows in grouped.values():
        for row in rows:
            add_chars(row['translation'])
    for row in supplements:
        add_chars(row['translation'])
    add_chars(NAMES['フィオナ'])
    for name in tables:
        for row in read_gstl((WORK / 'display_source/DATA.cpk/DATABASE' / name).read_bytes())['rows']:
            if 'NG_WORD' not in row['key'] and (not JP.search(row['value'])):
                add_chars(row['value'])
    font_changes = {}
    font_infos = {}
    fonts = {}
    for label in ('msgfont', 'sysfont'):
        source = (WORK / 'display_source/SYSTEM.cpk/window/font' / (label + '.ffu')).read_bytes()
        packed, font, info = build_font(source, required, label)
        font_changes['window/font/' + label + '.ffu'] = packed
        font_infos[label] = info
        fonts[label] = font
        path = OUT / 'fonts' / (label + '.ffu')
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(packed)
        print('FONT', label, info['glyphs'], info['native'], flush=True)
    save('font_proof.json', font_infos)
    checkpoint('BWS 两份霞鹜文楷字体已重建，实际 A64 解码与字形尺寸逐字核对通过；继续脚本重排和独立回读，尚未交付。')
    changes = dict(table_replacements)
    stats = Counter()
    lines_count = Counter()
    adjustments = []
    layout_rows = []
    for name in sorted(active_scripts):
        original = (WORK / 'scripts' / name).read_bytes()
        values = dict(script_edits[name])
        noops = set()
        for row in grouped.get(name, []):
            text = translated_text(row, adjustments)
            records = row['records']
            if records[0][1] == 'TEXT':
                lines = wrap(text, fonts['msgfont'])
                lines_count[len(lines)] += 1
                target = '#n'.join(lines)
                for index, record in enumerate(records):
                    off, role, ident, source, boundary = record
                    values[off + 56] = (source, target if index == 0 else '')
                    if index:
                        noops.add(off)
                layout_rows.append(dict(file=name, source_offset=records[0][0], source_id=records[0][2], source_slots=len(records), lines=lines, text=text, widths=[text_width(line, fonts['msgfont']) for line in lines]))
            else:
                assert len(records) == 1
                off, role, ident, source, boundary = records[0]
                values[off + 56] = (source, text)
            stats['translated_' + records[0][1].lower()] += 1
        if values:
            patched, position = rewrite_script(original, values, noops, stats)
            changes[name] = patched
            path = OUT / 'scripts' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(patched)
            for row in layout_rows:
                if row['file'] == name:
                    row['output_offset'] = position(row['source_offset'])
        print('SCRIPT', name, len(values), len(noops), flush=True)
    assert {(row['file'], row['id']) for row in adjustments} == NAME_EXCEPTIONS
    assert stats['translated_text'] == 49338 and stats['translated_title'] == 139 and (stats['translated_option'] == 64)
    save('supplements.json', supplements)
    save('layout_rows.json', layout_rows)
    save('script_proof.json', {'counts': dict(stats), 'display_counts': dict(nameplate_stats), 'lines_distribution': dict(lines_count), 'name_template_adjustments': adjustments, 'layout': {'outer_width': 1632, 'left_padding': 36, 'right_padding': 36, 'width': WIDTH, 'text_height': FONT_HEIGHT, 'glyph_spacing': SPACING, 'nominal_font_height': 37, 'advance': '(glyph_width+5)*56/37', 'native_window_init': '0x918D0', 'native_window_padding': '0x72530', 'native_text_setup': '0xDCDC0', 'native_measurement': '0x121450', 'redundant_slot_handler': '0xEE450', 'default_name': NAMES['フィオナ']}, 'runtime_tested': False})
    save('required_characters.json', sorted(required))
    rebuilt = OUT / 'cpk'
    rebuilt.mkdir(exist_ok=True)
    result = {}
    for name, replacements in (('DATA.cpk', changes), ('SYSTEM.cpk', font_changes)):
        result[name] = repack(WORK / 'resources/CONTENTS' / name, rebuilt / name, replacements)
        print('CPK', name, result[name], flush=True)
    summary = {'version': '0.2.0', 'title_id': TID, 'runtime_tested': False, 'cpk': result, 'scripts': dict(stats), 'display_counts': dict(nameplate_stats), 'system_table_supplements': sum((r['file'].startswith('DATABASE/') for r in supplements)), 'fonts': font_infos, 'layout': {'width': WIDTH, 'font_height': FONT_HEIGHT, 'lines_distribution': dict(lines_count)}, 'scope_notes': ['本篇与FD人工正文、名札、默认姓名、注册角色名、实际系统表及解锁提示。', '保留动态姓名宏、分支、语音、标志与原点击页界；图片文字及开发/其他标题遗留表未改。', '分行按默认姓名计算；自定义姓名的实际显示仍待运行复测。', '未启动游戏或操作实机；所有检查为静态回读和隔离CPU函数验证。']}
    archive = Path(_ptp_config.value('input_dfdc067a48')) / 'BLACK WOLVES SAGA -Weiβ und Schwarz-_简体中文修复测试补丁_v0.2.0.zip'
    assert not archive.exists(), archive
    prefix = f'atmosphere/contents/{TID}/romfs/CONTENTS/'
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as z:
        for name in result:
            z.write(rebuilt / name, prefix + name)
        z.writestr('校验报告.json', json.dumps(summary, ensure_ascii=False, indent=2))
        z.writestr('安装说明.txt', f"BLACK WOLVES SAGA -Weiβ und Schwarz- 简体中文修复测试补丁 v0.2.0\n标题 ID：{TID}{_ptp_config.value('text_data_14a4e08b3b')}")
        z.writestr('补译清单.json', json.dumps(supplements, ensure_ascii=False, indent=2))
        z.write(FONT.with_name('OFL.txt'), '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((info['output_sha256'] + '  ' + prefix + name + '\n' for name, info in result.items())))
    summary.update(archive=str(archive), archive_sha256=sha(archive.read_bytes()), archive_bytes=archive.stat().st_size)
    save('build_summary.json', summary)
    print('BUILD', summary['archive_sha256'], str(archive), flush=True)
if __name__ == '__main__':
    main()
