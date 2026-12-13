"""Independently read the delivered BWS archive and verify display semantics."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import struct
import zipfile
from PIL import Image, ImageDraw, ImageFont
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_S0, UC_ARM64_REG_S1
from bws_ffu_font import read_uf, utf8key, glyph
from bws_stcm_rewrite import layout, translated_text, NAME, u
from bws_repair_stcm import literals
from bws_gbnl import read as read_gbnl
from gstl_native import read as read_gstl
from prepare_bws_translation import CPK
from build_bws_repair import ROOT, WORK, OUT, FONT, TID, text_width, checkpoint, native_font_proof
from bws_display_translations import NAMES

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def f32(value):
    return struct.unpack('<I', struct.pack('<f', value))[0]

def native_advance(font_blob, samples, height=56, spacing=5, limit=1560):
    native = (WORK / 'main.flat').read_bytes()
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(0, len(native) + 65535 & ~65535)
    cpu.mem_write(0, native)
    base, state, scratch = (268435456, 536870912, 805306368)
    cpu.mem_map(base, len(font_blob) + 65535 & ~65535)
    cpu.mem_write(base, font_blob)
    cpu.mem_map(state, 262144)
    cpu.mem_map(scratch, 131072)
    cpu.reg_write(UC_ARM64_REG_X0, state)
    cpu.reg_write(UC_ARM64_REG_X1, base)
    cpu.reg_write(UC_ARM64_REG_SP, scratch + 126976)
    cpu.reg_write(UC_ARM64_REG_LR, scratch)
    cpu.emu_start(1419632, scratch, count=2000000)
    ctx, slot, message, glyphs = (scratch + 4096, scratch + 8192, scratch + 12288, scratch + 16384)
    cpu.mem_write(slot + 16, struct.pack('<Q', state))
    font = read_uf(font_blob)
    lines = []
    for text in samples:
        raw = re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', text.replace(NAME, NAMES['フィオナ']))
        cpu.mem_write(ctx, bytes(192))
        cpu.mem_write(message, bytes(160))
        cpu.mem_write(ctx + 40, struct.pack('<Q', glyphs))
        cpu.mem_write(ctx + 152, struct.pack('<Q', slot))
        for at, value in {64: 38, 68: 37, 76: 38, 96: 2, 120: 2}.items():
            cpu.mem_write(ctx + at, struct.pack('<I', value))
        for at, value in {100: spacing, 104: -1.4, 108: 1, 112: 1, 160: height / 37}.items():
            cpu.mem_write(ctx + at, struct.pack('<f', value))
        for char in raw:
            width, cell_height, _ = font.glyphs[font.mapping[utf8key(char)]]
            cpu.reg_write(UC_ARM64_REG_X0, message)
            cpu.reg_write(UC_ARM64_REG_X1, ctx)
            cpu.reg_write(UC_ARM64_REG_S0, f32(width))
            cpu.reg_write(UC_ARM64_REG_S1, f32(cell_height))
            cpu.reg_write(UC_ARM64_REG_LR, scratch)
            cpu.emu_start(1184288, scratch, count=3000)
        advance, = struct.unpack('<f', cpu.mem_read(ctx + 16, 4))
        expected = sum(((font.glyphs[font.mapping[utf8key(c)]][0] + spacing) * height / 37 for c in raw))
        assert abs(advance - expected) < 0.01, (text, advance, expected)
        right = 0
        for i in range(len(raw)):
            cell = bytes(cpu.mem_read(glyphs + i * 88, 88))
            center, = struct.unpack_from('<f', cell, 40)
            half, = struct.unpack_from('<f', cell, 24)
            scale, = struct.unpack_from('<f', cell, 32)
            right = max(right, center + half * scale)
        assert right <= limit + 0.01, (text, right)
        lines.append({'text': text, 'native_advance': advance, 'native_right': right})
    return {'native_placement': '0x121220', 'sampled_lines': len(lines), 'samples': lines, 'font_height': height, 'spacing': spacing, 'limit': limit}

def main():
    build = json.loads((OUT / 'build_summary.json').read_text('utf-8'))
    archive_path = Path(build['archive'])
    assert sha(archive_path.read_bytes()) == build['archive_sha256']
    with zipfile.ZipFile(archive_path) as z:
        assert z.testzip() is None
        assert len({p.casefold() for p in z.namelist()}) == len(z.namelist())
        checks = dict(((name, digest) for digest, name in (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines())))
        assert len(checks) == 2
        rebuilt = {}
        for name, digest in checks.items():
            payload = z.read(name)
            assert sha(payload) == digest
            leaf = Path(name).name
            path = OUT / 'independent' / leaf
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(payload)
            rebuilt[leaf] = path
        supplements = json.loads(z.read('补译清单.json'))
        assert supplements == json.loads((OUT / 'supplements.json').read_text('utf-8'))
    source_archives = {}
    patched_archives = {}
    payloads = {}
    counts = Counter()
    for leaf in rebuilt:
        old = CPK(str(WORK / 'resources/CONTENTS' / leaf))
        new = CPK(str(rebuilt[leaf]))
        source_archives[leaf] = old
        patched_archives[leaf] = new
        assert [e['name'] for e in old.entries] == [e['name'] for e in new.entries]
        for before, after in zip(old.entries, new.entries):
            source_packed = old._read(before['offset'], before['FileSize'])
            output_packed = new._read(after['offset'], after['FileSize'])
            if source_packed == output_packed:
                counts['unchanged_packed_members'] += 1
                continue
            blob = new.raw(after)
            payloads[after['name']] = blob
            counts['changed_members'] += 1
            assert len(blob) == after['ExtractSize']
            if blob.startswith(b'STCM2L'):
                source = old.raw(before)
                _, old_cmd, old_ref = layout(source)
                _, new_cmd, new_ref = layout(blob)
                assert len(old_cmd) == len(new_cmd) and len(old_ref) == len(new_ref)
                click_ops = lambda cs: [(op, n) for op, n, size in cs.values() if op in (1211, 1214)]
                assert click_ops(old_cmd) == click_ops(new_cmd)
                for a, b in zip(old_cmd.values(), new_cmd.values()):
                    assert a[1] == b[1]
                    if a[0] < 4096:
                        assert a[0] == b[0] or (a[0], b[0]) == (1210, 1202)
                counts['scripts'] += 1
                counts['commands'] += len(new_cmd)
                counts['references'] += len(new_ref)
                counts['noops'] += sum((op == 1202 and n == 1 for op, n, size in new_cmd.values()))
    fonts = {name: read_uf(payloads['window/font/' + name + '.ffu']) for name in ('msgfont', 'sysfont')}
    required = set(json.loads((OUT / 'required_characters.json').read_text('utf-8')))
    face_info = json.loads((OUT / 'font_proof.json').read_text('utf-8'))
    for name, font in fonts.items():
        source = next((e for e in source_archives['SYSTEM.cpk'].entries if e['name'] == 'window/font/' + name + '.ffu'))
        original = read_uf(source_archives['SYSTEM.cpk'].raw(source))
        assert font.prefix == original.prefix
        info = face_info[name]
        face = ImageFont.truetype(str(FONT), info['font_size'])
        for char in required:
            code = utf8key(char)
            assert code in font.mapping
            rendered = glyph(face, char, info['pixel_height'], info['baseline'], palette=original.prefix)
            assert font.glyphs[font.mapping[code]] == rendered
        counts['required_glyph_pixels'] += len(required)
    story = {(r['file'], r['records'][0][0]): r for r in (json.loads(line) for line in (WORK / 'aligned_rows.jsonl').open(encoding='utf-8'))}
    rows = json.loads((OUT / 'layout_rows.json').read_text('utf-8'))
    native_samples = []
    distribution = Counter()
    adjustments = []
    for row in rows:
        original = story[row['file'], row['source_offset']]
        expected = translated_text(original, adjustments)
        blob = payloads[row['file']]
        pos = row['output_offset'] + 56
        length = u(blob, pos - 4)
        actual = blob[pos:pos + length].rstrip(b'\x00').decode('utf-8')
        lines = actual.split('#n')
        assert ''.join(lines) == expected
        assert lines == row['lines']
        assert u(blob, row['output_offset']) == 1210
        for text in lines:
            assert text_width(text, fonts['msgfont']) <= 1560 + 1e-06
        distribution[len(lines)] += 1
        if len(lines) == 3 or len(native_samples) < 25:
            native_samples.extend(lines)
    assert len(rows) == 49338
    assert distribution == Counter({int(k): v for k, v in build['layout']['lines_distribution'].items()})
    counts['human_messages'] = len(rows)
    counts['default_names'] = 0
    index = {}
    for name, blob in payloads.items():
        if blob.startswith(b'STCM2L'):
            index[name] = Counter((row['text'] for row in literals(blob)))
            assert all((not re.search('[ぁ-ゖァ-ヺー]', row['text']) for row in literals(blob) if row['op'] == 1212))
    for row in supplements:
        name = row['file']
        if name.endswith('.gstr'):
            actual = {r['key']: r['value'] for r in read_gstl(payloads[name])['rows']}
            assert actual[row['key']] == row['translation']
        elif name.endswith('.gbin'):
            actual = {(r['row'], r['column']): r['text'] for r in read_gbnl(payloads[name])['values']}
            assert actual[row['row'], row['column']] == row['translation']
        else:
            assert index[name][row['translation']] > 0
            if row['role'] == 'default_name':
                counts['default_names'] += 1
    assert counts['default_names'] == 4
    assert not any(('フィオナ'.encode('utf-8') in payloads[name] for name in ('SCRIPT/0.DAT', 'SCRIPT_fd/0.DAT')))
    for leaf in ('strSystem.gstr', 'strNameEntry.gstr', 'strGame.gstr', 'strOption.gstr'):
        name = 'DATABASE/' + leaf
        entry = next((e for e in source_archives['DATA.cpk'].entries if e['name'] == name))
        before = read_gstl(source_archives['DATA.cpk'].raw(entry))['rows']
        after = read_gstl(payloads[name])['rows']
        for a, b in zip(before, after):
            assert (a['key'], a['id']) == (b['key'], b['id'])
            if 'NG_WORD' in a['key']:
                assert a['value'] == b['value']
    geometry = native_advance(payloads['window/font/msgfont.ffu'], native_samples)
    (OUT / 'native_layout_proof.json').write_text(json.dumps(geometry, ensure_ascii=False, indent=2), encoding='utf-8')
    image = Image.new('RGB', (1000, 205), (33, 36, 41))
    draw = ImageDraw.Draw(image)
    chars = NAMES['フィオナ'] + '纱，。！？「」…Aa09'
    for n, label in enumerate(('msgfont', 'sysfont')):
        font = fonts[label]
        x, y = (12, 16 + n * 92)
        baseline = face_info[label]['baseline']
        draw.line((0, y + baseline, 1000, y + baseline), fill=(82, 93, 103))
        for char in chars:
            w, h, packed = font.glyphs[font.mapping[utf8key(char)]]
            stride = (w + 7) // 8 * 8
            pixels = bytearray()
            for byte in packed:
                pixels.extend((byte >> 4, byte & 15))
            glyph_image = Image.new('RGBA', (w, h))
            colors = [tuple(font.prefix[8 + i * 4:12 + i * 4]) for i in range(16)] if font.prefix else [(255, 255, 255, i * 17) for i in range(16)]
            glyph_image.putdata([colors[pixels[j * stride + i]] for j in range(h) for i in range(w)])
            image.paste(glyph_image, (x, y), glyph_image)
            x += w + 12
    image.save(OUT / 'font_baseline_review.png')
    result = {'archive': str(archive_path), 'archive_sha256': build['archive_sha256'], 'title_id': TID, 'version': '0.2.0', 'counts': dict(counts), 'lines_distribution': dict(distribution), 'native_layout_samples': geometry['sampled_lines'], 'runtime_tested': False, 'status': 'independent_readback_pass'}
    (OUT / 'independent_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for archive in [*source_archives.values(), *patched_archives.values()]:
        archive.f.close()
    checkpoint('BWS v0.2.0 最终 ZIP 独立回读通过；197脚本、49,338人工对白、4默认名、两份字体及原生排字核对完成，尚未安装，未启动游戏。')
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
