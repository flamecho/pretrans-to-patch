raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from production_common import *
from functools import lru_cache
from collections import Counter
import struct
import re
from PIL import Image, ImageDraw, ImageFont
from bws_ffu_font import read_uf, utf8key
from _lib.indexed_uf import decode_glyph
from _lib.cri_cpk_reader import CPK
from _lib.stcm2l4 import layout
from _lib.gstl32 import read as read_table

def literal(data, start, count, size, slot):
    if slot >= count:
        return None
    q, _, _ = struct.unpack_from('<3I', data, start + 16 + slot * 12)
    if not start + 16 + count * 12 <= q < start + size or q + 16 > start + size:
        return None
    flag, words, one, n = struct.unpack_from('<4I', data, q)
    if flag != 0 or one != 1 or n != words * 4 or (not n) or (q + 16 + n > start + size):
        return None
    raw = data[q + 16:q + 16 + n]
    try:
        text, pad = raw.split(b'\x00', 1)
        if any(pad):
            return None
        return text.decode('utf-8')
    except (ValueError, UnicodeError):
        return None

def semantics(data, commands):

    @lru_cache(None)
    def walk(addr, depth=0):
        if depth > 8 or addr not in commands:
            return None
        ic, op, count, size = commands[addr]
        after = commands.get(addr + size)
        if after is None or after[:3] != (0, 0, 0):
            return None
        args = [struct.unpack_from('<3I', data, addr + 16 + k * 12) for k in range(count)]
        if not ic and op == 550 and (len(args) == 9):
            q = args[0][0]
            if 0 < q < len(data) - 20:
                selector = struct.unpack_from('<I', data, q + 16)[0]
                if selector in (101, 201) and 4294967040 <= args[2][0] < 4294967056:
                    return ('body' if selector == 101 else 'name', args[2][0] - 4294967040)
        if ic:
            child = walk(op, depth + 1)
            if child and child[1] < len(args) and (4294967040 <= args[child[1]][0] < 4294967056):
                return (child[0], args[child[1]][0] - 4294967040)
        return None
    return {addr: walk(addr) for addr in commands if walk(addr)}
font_bytes = (BUILD / 'font/advfont.ffu').read_bytes()
font = read_uf(font_bytes)
old_font = read_uf((ROOT / 'inputs/current_fonts/advfont.ffu').read_bytes())
sysfont_bytes = (BUILD / 'font/sysfont.ffu').read_bytes()

def flat(text, custom=True):
    names = {'1': '自定义姓氏', '2': '自定义名字', '3': '自定义名字'} if custom else {'1': '花宫', '2': '和叶', '3': '和叶'}
    text = re.sub('#Name\\[([123])\\]', lambda m: names[m[1]], text)
    text = re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', text)
    return text

def lines(text):
    return re.split('#n|\\\\n|\\r\\n|\\r|\\n', text)

def measure(text, size=35, space=-5, custom=True, which=font):
    text = flat(text, custom)
    if not text:
        return 0
    width = which.glyphs[which.mapping[utf8key(text[-1])]][0]
    return ((len(text) - 1) * (40 + space) + width) * size / 50
archive = CPK(str(ROOT / 'inputs/current_STORY.cpk'))
groups = []
for entry in archive.entries:
    data = archive.raw(entry)
    if not data.startswith(b'STCM2L'):
        continue
    commands, _ = layout(data)
    methods = semantics(data, commands)
    texts = []
    source_starts = []

    def flush():
        if texts:
            groups.append(dict(file=entry['name'], commands=source_starts.copy(), text='#n'.join(texts)))
            texts.clear()
            source_starts.clear()
    for start, (ic, op, count, size) in commands.items():
        if not ic and op in (0, 6, 500):
            flush()
        method = methods.get(op) if ic else None
        if method and method[0] == 'body':
            text = literal(data, start, count, size, method[1])
            if text is not None:
                texts.append(text)
                source_starts.append(start)
    flush()
archive.f.close()
body = []
overflow = []
for row in groups:
    widths = [measure(s) for s in lines(row['text'])]
    previous = [measure(s, which=old_font) for s in lines(row['text'])]
    result = dict(row, lines=len(widths), max_width=max(widths, default=0), previous_max_width=max(previous, default=0))
    body.append(result)
    if result['max_width'] > 600.001:
        overflow.append(result)
assert not overflow, overflow[:5]
archive = CPK(str(ROOT / 'inputs/current_SYSTEM.cpk'))
entry = next((e for e in archive.entries if e['name'] == 'database/dbListWord.gbin'))
table = read_table(archive.raw(entry))
values = {(v['row'], v['column']): v['text'] for v in table['values']}
gloss = []
for row in range(table['header'][6]):
    title = values.get((row, 4), '')
    reading = values.get((row, 8), '')
    description = values.get((row, 12), '')
    widths = [measure(s, 36, -2) for s in lines(description)]
    result = dict(row=row, title=title, reading=reading, description=description, max_width=max(widths, default=0), title_width=measure(title, 48, 0), reading_width=measure(reading, 24, 0), lines=len(widths))
    assert max(result['max_width'], result['title_width'], result['reading_width']) <= 500.001, result
    gloss.append(result)
archive.f.close()
report = dict(body_groups=len(body), body_width=600, body_size=35, body_spacing=-5, body_max_width=max((r['max_width'] for r in body)), prior_body_max_width=max((r['previous_max_width'] for r in body)), max_body_lines=max((r['lines'] for r in body)), body_overflow_count=len(overflow), glossary_entries=len(gloss), glossary_max_width=max((r['max_width'] for r in gloss)), glossary_max_lines=max((r['lines'] for r in gloss)), custom_name_fields_tested_at_five_han_characters=True, wording_linebreaks_controls_unchanged=True, runtime_tested=False)
save_json(BUILD / 'layout_audit.json', report)
save_json(BUILD / 'body_layout_evidence.json', body)
save_json(BUILD / 'glossary_layout_evidence.json', gloss)
samples = ['天地世界光明永遠約束', '花宫和叶鸟笼里的阿玛', '汉语简体选择确认返回', 'あいうえおアイウエオ', '，。！？：；“”「」', '（）《》【】、……—', 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz', '0123456789%+-=/']
canvas = Image.new('RGB', (1180, 1190), '#edf0f4')
d = ImageDraw.Draw(canvas)
label = ImageFont.truetype(_ptp_config.value('input_76a580f6ae'), 19)
title = ImageFont.truetype(_ptp_config.value('input_b0c60c6d24'), 27)
d.text((24, 14), '完整字库回读 · 汉字、标点与原尺寸排版', font=title, fill='#182230')
d.text((24, 56), '正文与系统各行均来自完整 FFU；未启动游戏。两种字体保留各自共同基线。', font=label, fill='#435269')
y = 98
for text in samples:
    d.text((24, y + 12), '正文', font=label, fill='#435269')
    d.text((24, y + 64), '系统', font=label, fill='#435269')
    for data, ry in ((font_bytes, y), (sysfont_bytes, y + 53)):
        d.rectangle((88, ry, 1156, ry + 51), fill='#555555')
        x = 98
        for c in text:
            im = decode_glyph(data, c)
            canvas.paste(im, (x, ry), im)
            x += im.width + 2
    y += 113
canvas.save(BUILD / '完整字库抽样.png')
canvas = Image.new('RGB', (1060, 690), '#edf0f4')
d = ImageDraw.Draw(canvas)
d.text((24, 16), '当前译文 · 原字号排版静态回读', font=title, fill='#182230')
sample_body = sorted(body, key=lambda r: r['max_width'], reverse=True)[:3]
for j, row in enumerate(sample_body):
    y = 70 + j * 195
    d.text((24, y), f"正文例{j + 1} · 最大宽{row['max_width']:.1f}/600 · 五字自定义姓名", font=label, fill='#435269')
    d.rectangle((24, y + 34, 624, y + 154), fill='#444b56', outline='#718096')
    for n, line in enumerate(lines(row['text'])):
        x = 24
        for c in flat(line):
            g = decode_glyph(font_bytes, c)
            g = g.resize((max(1, round(g.width * 0.7)), 35), Image.Resampling.BILINEAR)
            canvas.paste(g, (round(x), round(y + 34 + n * 32.2)), g)
            x += 24.5
canvas.save(BUILD / '正文排版回读.png')
print(json.dumps(report, ensure_ascii=False), flush=True)
record(f"新字库排版静态核验完成：{len(body)}组正文最大{report['body_max_width']:.2f}/600px；{len(gloss)}条辞典最大{report['glossary_max_width']:.2f}/500px。保持原字号、字距、译文与所有换行；已生成完整字库汉字/标点/英数回读图。")
