"""Build and independently inspect the final native Senjou story-patch ZIP."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import zipfile
from PIL import ImageFont
from bws_ffu_font import read_uf, glyph
from build_bws_patch import CPK
from build_senjou_scripts import LINE_LIMIT, line_tokens
from cpk_stream_repack import repack, verify as verify_cpk, file_sha
from ghp_stcm_rewrite import layout
from senjou_names import DEFAULT_NAME_FIELDS
from senjou_font import OUTLINE_WIDTH, outlined_glyph
TITLE = '01002080191CE000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/CONTENTS/'
ROOT = Path(__file__).resolve().parents[1]

def readjson(path):
    return json.loads(path.read_text('utf-8'))

def u(data, p):
    return struct.unpack_from('<I', data, p)[0]

def name_manifest(work):
    result = {}
    for line in (work / 'name_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        source = row['source']
        translation = row['translation']
        entry = result.setdefault(source, {'source': source, 'translation': translation, 'translation_source': row['translation_source'], 'occurrences': 0})
        assert entry['translation'] == translation and entry['translation_source'] == row['translation_source']
        entry['occurrences'] += 1
    return [result[source] for source in sorted(result)]

def static_text_manifest(work):
    result = {}
    for line in (work / 'aligned_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        if row.get('category') not in ('system_notice', 'chapter'):
            continue
        key = (row['category'], row['source'])
        entry = result.setdefault(key, {'category': row['category'], 'source': row['source'], 'translation': row['translation'], 'translation_source': row['translation_source'], 'occurrences': 0})
        assert entry['translation'] == row['translation']
        assert entry['translation_source'] == row['translation_source']
        entry['occurrences'] += 1
    return [result[key] for key in sorted(result)]

def changes(work, name):
    if name == 'GAME.cpk':
        return {p.relative_to(work / 'scripts_ready').as_posix(): p for p in (work / 'scripts_ready/script').glob('*')}
    assert name == 'SYSTEM.cpk'
    return {'window/font/msgfont.ffu': work / 'font_ready/msgfont.ffu', 'window/font/sysfont.ffu': work / 'font_ready/sysfont.ffu'}

def combine(work, out):
    assert not out.exists(), out
    ready = work / 'cpk_ready_v0.2.5'
    ready.mkdir(exist_ok=True)
    results = {}
    for name in ('GAME.cpk', 'SYSTEM.cpk'):
        target = ready / name
        action = verify_cpk if target.exists() else repack
        results[name] = action(work / 'resources/CONTENTS' / name, target, changes(work, name))
        print('Streaming CPK readback PASS', name, results[name], flush=True)
    font = readjson(work / 'font_ready/proof.json')
    script = readjson(work / 'scripts_ready/proof.json')
    names = name_manifest(work)
    static_texts = static_text_manifest(work)
    report = _ptp_config.value('text_mapping_2d64d3487b')
    text = f"戦場の円舞曲 for Nintendo Switch 简体中文剧情、名札与系统表测试补丁 v0.2.5\n适用标题 ID：{TITLE}{_ptp_config.value('text_data_53c8a95158')}{len(font['extension']):,} 个。\n保留主角动态姓名宏；默认姓名初值「ラン」已翻译为「兰」（两处字段）。系统菜单和图片尚未完成。\n正文按每行最多 25 个字符拆分，共增加 {script['counts']['inserted_soft_lines']} 条原生同框 BODY 续行；保留原等待、语音、分支和完整译文。\n`msgfont.ffu` 使用白色字芯与独立黑色外描边（{font['black_outline_width_pixels']}{_ptp_config.value('text_data_bb1f1f682c')}"
    with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        for name in results:
            print('Writing ZIP', name, flush=True)
            z.write(ready / name, PREFIX + name)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        z.writestr('中文编码映射.json', json.dumps(font['extension'], ensure_ascii=False, indent=2) + '\n')
        z.writestr('名札翻译来源.json', json.dumps(names, ensure_ascii=False, indent=2) + '\n')
        z.writestr('默认名翻译来源.json', json.dumps(list(DEFAULT_NAME_FIELDS), ensure_ascii=False, indent=2) + '\n')
        z.writestr('系统与章节翻译.json', json.dumps(static_texts, ensure_ascii=False, indent=2) + '\n')
        z.writestr('源记录适配.json', json.dumps(script['events'], ensure_ascii=False, indent=2) + '\n')
        z.writestr('安装说明.txt', text)
        z.write(ROOT / 'resources/fonts/OFL.txt', '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((v['output_sha256'] + '  ' + PREFIX + n + '\n' for n, v in results.items())))
    print('ZIP written; independent content verification starts', flush=True)

def decoder(extension):
    aliases = {bytes.fromhex(row['code']): row['char'] for row in extension}

    def decode(blob):
        pos = 0
        out = []
        while pos < len(blob):
            n = 2 if 129 <= blob[pos] <= 159 or 224 <= blob[pos] <= 252 else 1
            part = blob[pos:pos + n]
            out.append(aliases[part] if part in aliases else part.decode('cp932'))
            pos += n
        return ''.join(out)
    return decode

def verify_script(old, new, rows, decode, stats, widths, oldfont, font, encoding, added, default_name_fields=()):
    a, ar = layout(old, 1)
    b, br = layout(new, 1)
    assert len(b) == len(a) + sum((row['lines'] for row in added.values()))
    locations = {}
    extras = {}
    newpoints = iter(b)
    extra_refs = set()
    for p in a:
        locations[p] = next(newpoints)
        if p in added:
            sequence = []
            for _ in range(added[p]['lines']):
                q = next(newpoints)
                assert b[q][:2] == (1210, 1) and u(new, q + 12) == q + 24
                assert new[q + 16:q + 24] == old[p + 16:p + 24] and new[q + b[q][2] - 4:q + b[q][2]] == b'\x00' * 4
                sequence.append(q)
                extra_refs.add(q + 12)
            extras[p] = sequence
    assert next(newpoints, None) is None and len(br) == len(ar) + len(extra_refs)
    patches = {}
    targets = {}
    ends = []
    delta = []
    owner_deltas = Counter()

    def text_width(text, f, enc):
        text = text.replace('#Name[1]', 'ラン').replace('\t', '')
        total = 0
        for c in text:
            raw = bytes.fromhex(enc[c]) if enc is not None and c in enc else c.encode('cp932')
            index = f.mapping.get(int.from_bytes(raw, 'big'))
            if index is not None:
                total += f.glyphs[index][0]
        return total
    for row in rows:
        raw = ''.join((r[4] for r in row['records']))
        want = row['translation']
        if '#Name[1]' in raw:
            assert want.count('兰') == raw.count('#Name[1]')
            want = want.replace('兰', '#Name[1]')
        if '\t' in raw:
            assert Path(row['file']).name == '875' and raw.count('\t') == 1
            at = round(len(want) * raw.index('\t') / len(raw))
            want = want[:at] + '\t' + want[at:]
        actual = []
        for off, op, k, end, source in row['records']:
            newoff = locations[off]
            data = off + 28 + 12 * k
            newdata = newoff + 28 + 12 * k
            oldlen = u(old, data - 4)
            newlen = u(new, newdata - 4)
            assert data + oldlen == end and u(new, newdata - 12) * 4 == newlen
            assert u(new, newdata - 16) == 0 and u(new, newdata - 8) == 1
            value = new[newdata:newdata + newlen]
            zero = value.find(0)
            assert zero >= 0 and (not any(value[zero:])) and (newlen == zero + 4 & ~3)
            value = decode(value[:zero])
            actual.append(value)
            if row['kind'] == 'B':
                assert len(line_tokens(value)) <= LINE_LIMIT, (row['file'], off, value)
                stats['max_body_line_chars'] = max(stats['max_body_line_chars'], len(line_tokens(value)))
            entry = (oldlen, newdata, newlen)
            if data in patches:
                assert patches[data] == entry and targets[data] == value
            else:
                patches[data] = entry
                targets[data] = value
                owner_deltas[off] += newlen - oldlen
                source_width = text_width(source, oldfont, None)
                target_width = text_width(value, font, encoding)
                if row['kind'] == 'N':
                    widths['name_source_max'] = max(widths.get('name_source_max', 0), source_width)
                    widths['name_target_max'] = max(widths.get('name_target_max', 0), target_width)
                    assert target_width <= source_width, (row['file'], source, value, source_width, target_width)
                    stats['unique_name_slots'] += 1
                elif row['kind'] == 'C':
                    widths['chapter_source_max'] = max(widths.get('chapter_source_max', 0), source_width)
                    widths['chapter_target_max'] = max(widths.get('chapter_target_max', 0), target_width)
                    assert target_width <= source_width, (row['file'], source, value, source_width, target_width)
                    stats['unique_chapter_slots'] += 1
                    stats['unique_text_slots'] += 1
                else:
                    widths['source_max'] = max(widths.get('source_max', 0), source_width)
                    widths['target_max'] = max(widths.get('target_max', 0), target_width)
                    stats['unique_text_slots'] += 1
                    stats['unique_choices' if row['kind'] == 'O' else 'body_slots'] += 1
            for q in extras.get(off, []):
                at = q + 40
                length = u(new, at - 4)
                chunk = new[at:at + length]
                zero = chunk.find(0)
                assert zero >= 0 and (not any(chunk[zero:])) and (u(new, at - 12) * 4 == length)
                assert u(new, at - 16) == 0 and u(new, at - 8) == 1 and (at + length + 4 == q + b[q][2])
                part = decode(chunk[:zero])
                actual.append(part)
                assert '#Name' not in part and text_width(part, font, encoding) <= 1665
                assert len(line_tokens(part)) <= LINE_LIMIT, (row['file'], q, part)
                stats['max_body_line_chars'] = max(stats['max_body_line_chars'], len(line_tokens(part)))
                widths['target_max'] = max(widths.get('target_max', 0), text_width(part, font, encoding))
                stats['inserted_soft_lines'] += 1
        assert ''.join(actual) == want, (row['file'], row['records'][0][0], want, ''.join(actual))
        assert ''.join(actual).count('#Name[1]') == raw.count('#Name[1]')
        if row['kind'] == 'B':
            stats['body_output_lines'] += sum((bool(part) for part in actual))
            stats['translated_system_notice_groups' if row.get('category') == 'system_notice' else 'translated_body_groups'] += 1
        elif row['kind'] == 'C':
            stats['translated_chapter_index_groups'] += 1
        else:
            stats[{'O': 'choice_occurrences', 'N': 'translated_name_records'}[row['kind']]] += 1
    moves = [(at + ol, nl - ol) for at, (ol, na, nl) in patches.items()]
    insertion_sizes = {p + a[p][2]: sum((b[q][2] for q in seq)) for p, seq in extras.items()}
    moves.extend(insertion_sizes.items())
    d = 0
    for at, diff in sorted(moves):
        d += diff
        ends.append(at)
        delta.append(d)

    def translate(p):
        i = bisect_right(ends, p) - 1
        return p + (delta[i] if i >= 0 else 0)
    default_name_patches = []
    for field in default_name_fields:
        data_at = field['data_offset']
        command_offset = field['command_offset']
        oldlen = u(old, data_at - 4)
        assert command_offset in locations and oldlen == 8
        assert old[data_at:data_at + oldlen].split(b'\x00', 1)[0].decode('cp932') == field['source']
        newdata = translate(data_at)
        newcommand = locations[command_offset]
        assert newdata - newcommand == data_at - command_offset
        assert (u(new, newdata - 16), u(new, newdata - 12), u(new, newdata - 8), u(new, newdata - 4)) == (0, oldlen // 4, 1, oldlen)
        chunk = new[newdata:newdata + oldlen]
        zero = chunk.find(0)
        assert zero >= 0 and (not any(chunk[zero:])) and (decode(chunk[:zero]) == field['translation'])
        default_name_patches.append((data_at, oldlen, oldlen))
        stats['translated_default_name_fields'] += 1
    assert [translate(p) for p in a] == list(locations.values())
    for at, (ol, na, nl) in patches.items():
        assert na == translate(at)
    original_refs = [q for q in br if q not in extra_refs]
    assert [translate(p) for p in ar] == original_refs
    for p, q in zip(ar, original_refs):
        assert u(new, q) == translate(u(old, p))
    skips = {p: (4, 4) for p in ar}
    for at, (oldlen, newat, newlen) in patches.items():
        skips[at] = (oldlen, newlen)
        skips[at - 12] = (4, 4)
        skips[at - 4] = (4, 4)
    for p, diff in owner_deltas.items():
        q = locations[p]
        assert u(new, q + 8) - u(old, p + 8) == diff
        skips[p + 8] = (4, 4)
    skip_list = [(p, ol, nl) for p, (ol, nl) in skips.items()] + default_name_patches + [(p, 0, n) for p, n in insertion_sizes.items()]
    last_old = last_new = 0
    for p, oldlen, newlen in sorted(skip_list, key=lambda row: (row[0], row[1] != 0)):
        q = translate(p) - (newlen if oldlen == 0 else 0)
        assert p >= last_old and q >= last_new
        assert old[last_old:p] == new[last_new:q], (p, q)
        last_old = p + oldlen
        last_new = q + newlen
    assert old[last_old:] == new[last_new:]
    stats['verified_commands'] += len(b)
    stats['verified_original_commands'] += len(a)
    stats['verified_references'] += len(br)

def verify(work, out):
    fontproof = readjson(work / 'font_ready/proof.json')
    decode = decoder(fontproof['extension'])
    adaptations = defaultdict(dict)
    for row in readjson(work / 'scripts_ready/proof.json')['events']:
        if 'insert_before' in row:
            adaptations[row['script']][row['offset']] = row
    rows = defaultdict(list)
    for line in (work / 'aligned_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        rows[row['file']].append(row)
    for line in (work / 'name_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        rows[row['file']].append(row)
    default_names = list(DEFAULT_NAME_FIELDS)
    default_names_by_file = defaultdict(list)
    for row in default_names:
        default_names_by_file[row['file']].append(row)
    names = name_manifest(work)
    static_texts = static_text_manifest(work)
    assert len(names) == 134
    assert len(static_texts) == 42
    extracted = work / 'zip_readback_v0.2.5'
    extracted.mkdir(exist_ok=True)
    with zipfile.ZipFile(out) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        sums = {name: digest for digest, name in (s.split('  ', 1) for s in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert set(sums) == {PREFIX + n for n in ('GAME.cpk', 'SYSTEM.cpk')}
        report = json.loads(z.read('校验报告.json'))
        assert report['title_id'] == TITLE and report['patch_version'] == '0.2.5' and (not report['runtime_tested'])
        assert report['default_name'] == _ptp_config.value('text_mapping_717765d9d5')
        assert json.loads(z.read('中文编码映射.json')) == fontproof['extension']
        assert json.loads(z.read('名札翻译来源.json')) == names
        assert json.loads(z.read('默认名翻译来源.json')) == default_names
        assert json.loads(z.read('系统与章节翻译.json')) == static_texts
        for name in ('GAME.cpk', 'SYSTEM.cpk'):
            p = extracted / name
            with z.open(PREFIX + name) as src, p.open('wb') as dest:
                shutil.copyfileobj(src, dest, 8 * 1024 * 1024)
            assert file_sha(p) == sums[PREFIX + name]
            info = verify_cpk(work / 'resources/CONTENTS' / name, p, changes(work, name))
            assert info == report['cpk'][name]
            print('Final ZIP CPK and unchanged-member comparison PASS', name, flush=True)
        for name in z.namelist():
            if name not in sums:
                z.read(name)
    oldcpk = CPK(str(work / 'resources/CONTENTS/GAME.cpk'))
    newcpk = CPK(str(extracted / 'GAME.cpk'))
    syscpk = CPK(str(extracted / 'SYSTEM.cpk'))
    stats = Counter()
    widths = {}
    try:
        font_entries = {entry['name']: entry for entry in syscpk.entries}
        font_data = syscpk.raw(font_entries['window/font/msgfont.ffu'])
        system_data = syscpk.raw(font_entries['window/font/sysfont.ffu'])
        assert hashlib.sha256(font_data).hexdigest() == fontproof['font_sha256']
        assert hashlib.sha256(system_data).hexdigest() == fontproof['sysfont_sha256']
        font = read_uf(font_data)
        original_font = read_uf((work / 'fonts/msgfont.ffu').read_bytes())
        system_font = read_uf(system_data)
        original_system = read_uf((work / 'fonts/sysfont.ffu').read_bytes())
        assert font.mapping == original_font.mapping
        assert all((system_font.mapping[code] == index for code, index in original_system.mapping.items()))
        assert len(system_font.glyphs) == len(original_system.glyphs) + len(fontproof['sysfont_extension'])
        assert fontproof['advance_widths_preserved'] and fontproof['sysfont_advance_widths_preserved']
        assert fontproof['black_outline_width_pixels'] == OUTLINE_WIDTH and fontproof['fill_stroke_width_pixels'] == 0
        lookup = {e['name']: e for e in newcpk.entries}
        for e in oldcpk.entries:
            if e['dir'] != 'script':
                continue
            old = oldcpk.raw(e)
            if not old.startswith(b'STCM2L'):
                continue
            new = newcpk.raw(lookup[e['name']])
            if e['name'] in rows:
                verify_script(old, new, rows[e['name']], decode, stats, widths, original_font, font, fontproof['encoding'], adaptations[e['name']], default_names_by_file[e['name']])
                stats['changed_scripts'] += 1
            else:
                assert new == old
                cmds, refs = layout(old, 1)
                stats['verified_commands'] += len(cmds)
                stats['verified_original_commands'] += len(cmds)
                stats['verified_references'] += len(refs)
            stats['all_native_scripts'] += 1
        face = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), 64)
        system_face = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), fontproof['sysfont_font_size'])
        required = set('ラン')
        for group in rows.values():
            for row in group:
                if row.get('translation'):
                    required.update((c for c in row['translation'] if ord(c) >= 32))
        for row in default_names:
            required.update(row['translation'])
        for c in required:
            code = bytes.fromhex(fontproof['encoding'][c])
            index = font.mapping[int.from_bytes(code, 'big')]
            assert decode(code) == c
            assert font.glyphs[index][0] == original_font.glyphs[index][0]
            if not c.isspace() and c not in fontproof['width_only_characters']:
                width = original_font.glyphs[index][0]
                outlined = outlined_glyph(face, c, 76, 62, OUTLINE_WIDTH, font.prefix, width)
                assert font.glyphs[index] == outlined, (c, index)
                stats['verified_black_outline_glyphs'] += 1
            code_value = int.from_bytes(code, 'big')
            system_index = system_font.mapping[code_value]
            original_system_index = original_system.mapping.get(code_value)
            if original_system_index is not None:
                assert system_index == original_system_index
                system_width = original_system.glyphs[original_system_index][0]
            else:
                extension = next((row for row in fontproof['sysfont_extension'] if row['char'] == c))
                assert system_index == extension['index']
                system_width = extension['width']
            if not c.isspace() and c not in fontproof['width_only_characters']:
                system_glyph = glyph(system_face, c, fontproof['sysfont_height'], fontproof['sysfont_baseline'], palette=system_font.prefix, advance_width=system_width)
                assert system_font.glyphs[system_index] == system_glyph, (c, system_index)
                stats['verified_sysfont_glyphs'] += 1
            stats['verified_required_characters'] += 1
        for row in fontproof['extension']:
            assert font.mapping[int(row['code'], 16)] == row['index']
            assert font.glyphs[row['index']] != original_font.glyphs[row['index']]
            stats['verified_extension_glyphs'] += 1
        for row in fontproof['sysfont_extension']:
            index = system_font.mapping[int(row['code'], 16)]
            assert index == row['index'] and system_font.glyphs[index][0] == row['width']
            stats['verified_sysfont_extensions'] += 1
    finally:
        oldcpk.f.close()
        newcpk.f.close()
        syscpk.f.close()
    assert stats['translated_body_groups'] == 35646 and stats['translated_system_notice_groups'] == 16968
    assert stats['translated_chapter_index_groups'] == 24611 and stats['choice_occurrences'] == 396
    assert stats['unique_choices'] == 368 and stats['unique_chapter_slots'] == 24611
    assert stats['unique_text_slots'] == 94686 and stats['body_slots'] == 69707
    name_rows = sum((1 for _ in (work / 'name_rows.jsonl').open(encoding='utf-8')))
    assert stats['translated_name_records'] == name_rows and stats['unique_name_slots'] == name_rows
    expected_soft_lines = sum((row['lines'] for events in adaptations.values() for row in events.values()))
    assert stats['verified_original_commands'] == 1951043
    assert stats['verified_commands'] == 1951043 + expected_soft_lines and stats['all_native_scripts'] == 707
    assert stats['inserted_soft_lines'] == expected_soft_lines and widths['target_max'] <= 1665
    assert stats['translated_default_name_fields'] == len(default_names)
    assert stats['max_body_line_chars'] <= LINE_LIMIT
    result = dict(stats, width_probe=widths, width_basis='25 Unicode text tokens per BODY line by user requirement; not a verified native frame-width measurement', body_line_limit_chars=LINE_LIMIT, black_outline_width_pixels=fontproof['black_outline_width_pixels'], sysfont_height=fontproof['sysfont_height'], sysfont_font_size=fontproof['sysfont_font_size'], archive_sha256=file_sha(out), archive_bytes=out.stat().st_size, runtime_tested=False)
    (work / 'zip_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Senjou final ZIP independent static verification PASS', result, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('--verify-only', action='store_true')
    a = p.parse_args()
    if not a.verify_only:
        combine(a.work, a.archive)
    verify(a.work, a.archive)
