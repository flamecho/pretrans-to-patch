"""Read the final GHP ZIP back through its script, font and layout consumers."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter, defaultdict
import argparse
import json
from pathlib import Path
import re
import struct
import zipfile
from PIL import ImageFont
from build_ghp_native_wrap import CLOSE, OPEN
from build_ghp_repair import CPK, EXEFS_PREFIX, FONT, MACRO, MARKER, OUT, PREFIX, TID, WORK, checkpoint, message_marker, sha
from bws_ffu_font import glyph, read_uf, utf8key
from ghp_font_repair import native_font_proof
from ghp_native_renderer import Renderer
from ghp_stcm_rewrite import NAMES, aligned, layout, render, u
from gstl_native import read as gstl_read
from stcm_typed_rewrite import verify as typed_verify

def json_file(name):
    return json.loads((OUT / name).read_text('utf-8'))

def ips_image(payload, path, proof):
    nso = (WORK / 'main').read_bytes()
    assert path == EXEFS_PREFIX + nso[64:96].hex().upper() + '.ips'
    image = bytearray((WORK / 'main.flat').read_bytes())
    assert sha(image) == proof['source_sha256']
    assert sha(payload) == proof['ips_sha256']
    assert payload.startswith(b'PATCH') and payload.endswith(b'EOF')
    offset, previous_end, patches = (5, 0, {})
    while offset < len(payload) - 3:
        address = int.from_bytes(payload[offset:offset + 3], 'big') - 256
        length = int.from_bytes(payload[offset + 3:offset + 5], 'big')
        offset += 5
        assert previous_end <= address and 0 < length <= len(payload) - 3 - offset
        previous_end = address + length
        assert previous_end <= len(image)
        patches[address] = length
        image[address:previous_end] = payload[offset:offset + length]
        offset += length
    assert offset == len(payload) - 3 and sha(image) == proof['image_sha256']
    assert patches[1110704] == patches[1108352] == 4
    for row in proof['native_strings']:
        start = int(row['new_offset'], 16)
        expected = row['translation'].encode('utf-8') + b'\x00'
        assert image[start:start + len(expected)] == expected
    return (bytes(image), len(patches))

def get_payloads(archive, summary, script_proofs, counts):
    updated = {}
    proof = summary['native']
    with zipfile.ZipFile(archive) as package:
        assert package.testzip() is None
        assert len({path.casefold() for path in package.namelist()}) == len(package.namelist())
        manifest = dict(((path, digest) for digest, path in (line.split('  ', 1) for line in package.read('SHA256SUMS.txt').decode('ascii').splitlines())))
        ips_path = EXEFS_PREFIX + proof['build_id'] + '.ips'
        names = set(summary['cpk'])
        assert names == {'STORY_01.CPK', 'STORY_02.CPK', 'SYSTEM.CPK'}
        assert set(manifest) == {PREFIX + name for name in names} | {ips_path}
        image, counts['ips_records'] = ips_image(package.read(ips_path), ips_path, proof)
        assert manifest[ips_path] == proof['ips_sha256']
        assert json.loads(package.read('补译清单.json')) == json_file('supplements.json')
        for name in sorted(names):
            payload = package.read(PREFIX + name)
            assert sha(payload) == manifest[PREFIX + name] == summary['cpk'][name]['output_sha256']
            path = OUT / 'independent' / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(payload)
            original, rebuilt = (CPK(str(WORK / 'resources' / name)), CPK(str(path)))
            stem = Path(name).stem
            changed = set()
            try:
                assert len(rebuilt.entries) == len(original.entries) == summary['cpk'][name]['members']
                for before, after in zip(original.entries, rebuilt.entries):
                    assert before['name'] == after['name']
                    member = stem + '/' + after['name']
                    same = original._read(before['offset'], before['FileSize']) == rebuilt._read(after['offset'], after['FileSize'])
                    if same and member not in script_proofs:
                        assert before['ExtractSize'] == after['ExtractSize']
                        counts['unchanged_packed_members'] += 1
                        continue
                    changed.add(member)
                    updated[member] = (original.raw(before), rebuilt.raw(after))
                    assert len(updated[member][1]) == after['ExtractSize']
            finally:
                original.f.close()
                rebuilt.f.close()
            assert len(changed) == summary['cpk'][name]['updated']
    return (updated, image, manifest)

def verify_script(source, patched, proof):
    assert sha(source) == proof['source_sha256'] and sha(patched) == proof['output_sha256']
    values = {int(field): text for field, text in proof['targets'].items()}
    before, _ = layout(source)
    after, _ = layout(patched)
    assert len(before) == len(after)
    offsets = dict(zip(before, after))
    entries = {**offsets, **{old + 12: new + 12 for old, new in offsets.items() if before[old] == after[new] == (0, 0, 16)}}
    restored = bytearray(patched)
    for address in proof['noops']:
        destination = offsets[address]
        target, count, _ = before[address]
        assert target in entries and count == 1 and (u(source, address - 4) == 1)
        assert after[destination][:2] == (60, 1) and u(patched, destination - 4) == 0
        struct.pack_into('<II', restored, destination - 4, 1, entries[target])
    actual, checked = typed_verify(source, restored, values)
    assert actual == values and checked['commands'] == proof['commands']
    return actual

def verify_fonts(updated, summary, counts):
    fonts = {}
    required = set(json_file('required_characters.json'))
    for label, info in summary['fonts'].items():
        original, packed = updated.pop('SYSTEM/WINDOW/FONT/' + label + '.ffu')
        font = read_uf(packed)
        old = read_uf(original)
        assert sha(packed) == info['sha256'] and len(font.glyphs) == info['glyphs']
        assert font.prefix == old.prefix and font.footer == old.footer
        faces = {int(height): ImageFont.truetype(str(FONT), size['font_size']) for height, size in info['sizes'].items()}
        for char in required:
            cell = font.glyphs[font.mapping[utf8key(char)]]
            height = cell[1]
            assert cell == glyph(faces[height], char, height, info['sizes'][str(height)]['baseline'], palette=old.prefix), (label, char)
        assert native_font_proof(packed, required) == info['native']
        counts['verified_glyphs'] += len(font.glyphs)
        counts['required_glyph_drawings'] += len(required)
        fonts[label] = packed
    return fonts

def verify_layout(image, font_blobs, messages, spacing_revision=False, width_reduction=0, fd_layout=False):
    renderer = Renderer(image, font_blobs)
    plain = lambda text: MACRO.sub('', text).replace('#n', '')
    names = re.compile('#Name\\[(\\d+)\\]')
    fixtures = [(MARKER, text, visible) for text, visible in [('中' * 60, '中' * 60), ('中' * 25 + '。' + '文' * 30, '中' * 25 + '。' + '文' * 30), ('#Color[1]「' + '中' * 55 + '。」', '「' + '中' * 55 + '。」'), ('中' * 24 + '「中文」', '中' * 24 + '「中文」'), ('#Scale[2]「中文放大字」', '「中文放大字」'), ('#Pos[40,4]#Scale[1.2]「要是那样做的话，在陨石来之前地球就先灰飞烟灭了！！」', '「要是那样做的话，在陨石来之前地球就先灰飞烟灭了！！」'), ('#Pos[70,7]#Scale[2]「唔……！？」', '「唔……！？」')]]
    rows = sorted(messages, key=lambda row: len(row['text']), reverse=True)
    selected = rows[:150] + rows[::211] + [row for row in rows if MACRO.search(row['text']) and (not names.search(row['text']))]
    for row in selected:
        marker = message_marker(row['file'], fd_layout)
        expanded = names.sub(lambda match: NAMES[int(match[1])], row['text'])
        fixtures.append((marker, expanded, plain(expanded)))
        if names.search(row['text']):
            custom = names.sub('自定义测试名', row['text'])
            fixtures.append((marker, custom, plain(custom)))
    widths = {'body': 900 - width_reduction, 'log': 896 - width_reduction}
    samples = defaultdict(Counter)
    for marker, text, expected in dict.fromkeys(fixtures):
        for mode, call in (('body', 362636), ('log', 302916)):
            width = widths[mode] + (81 if marker != MARKER else 0)
            result = renderer.render(marker + text, call_site=call)
            lines = result['lines']
            assert ''.join((line['text'] for line in lines)) == expected, (mode, text, lines)
            assert result['flag'] >> 16 == 32768 + width
            assert all((line['right'] <= width + 0.02 for line in lines)), (mode, text, lines)
            for left, right in zip(lines, lines[1:]):
                assert left['text'][-1] not in OPEN and right['text'][0] not in CLOSE, (mode, text, lines)
            samples[mode][len(lines)] += 1
    body = renderer.render(MARKER + '中' * 60)
    expected_body = [19, 19, 19, 3] if width_reduction else [22, 22, 16] if spacing_revision else [25, 25, 10]
    assert [len(line['text']) for line in body['lines']] == expected_body
    unmarked = renderer.render('中' * 60)
    assert len(unmarked['lines']) == 1 and unmarked['flag'] == 8
    wider = renderer.render(MARKER + '中' * 60, padding=0)
    expected_wider = [20, 20, 20] if width_reduction else [23, 23, 14] if spacing_revision else [26, 26, 8]
    assert [len(line['text']) for line in wider['lines']] == expected_wider
    return {'widths': widths, 'sampled_layouts': {mode: dict(lines) for mode, lines in samples.items()}, 'body_example': body['lines'], 'runtime_tested': False}

def main():
    global OUT, EXEFS_PREFIX
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=OUT)
    parser.add_argument('--exefs-prefix', default=EXEFS_PREFIX)
    args = parser.parse_args()
    OUT, EXEFS_PREFIX = (args.directory.resolve(), args.exefs_prefix)
    summary = json_file('build_summary.json')
    fd_layout = 'fd_layout' in summary
    path = Path(summary['archive'])
    assert sha(path.read_bytes()) == summary['archive_sha256']
    counts = Counter()
    script_proofs = json_file('script_proof.json')
    updated, image, manifest = get_payloads(path, summary, script_proofs, counts)
    font_blobs = verify_fonts(updated, summary, counts)
    tables = json_file('table_proof.json')
    table_values = {}
    for name, proof in tables.items():
        file = 'SYSTEM/DATABASE/' + name
        old, new = (gstl_read(blob)['rows'] for blob in updated.pop(file))
        assert len(old) == len(new)
        table_values[file] = {after['key']: after['value'] for after in new}
        for before, after in zip(old, new):
            assert (after['key'], after['id']) == (before['key'], before['id'])
            assert after['value'] == proof['values'].get(before['key'], before['value'])
            counts['table_rows'] += 1
    assert set(updated) == set(script_proofs)
    values = {key: verify_script(*updated[key], proof) for key, proof in script_proofs.items()}
    counts['scripts'] = len(values)
    counts['restored_continuations'] = sum((len(proof['noops']) for proof in script_proofs.values()))
    messages = {(row['file'], row['source_field']): row for row in json_file('messages.json')}
    events = []
    for (archive, script), rows in aligned(WORK).items():
        key = archive + '/' + script
        patched = updated[key][1]
        for row in rows:
            parts = render(row, events)
            field, _, _, role = row['records'][0]
            if role == 'TEXT':
                message = messages[key, field]
                marker = message_marker(key, fd_layout)
                expected = marker + ''.join(parts)
                offset = message['output_field']
                actual = patched[offset + 16:offset + 16 + u(patched, offset + 12)].rstrip(b'\x00').decode('utf-8')
                assert values[key][field] == actual == expected == marker + message['text']
                assert all((values[key][record[0]] == '' for record in row['records'][1:]))
                counts['human_messages'] += 1
            else:
                assert all((values[key][record[0]] == part for record, part in zip(row['records'], parts)))
                counts['human_choices'] += 1
    assert len(events) == 2 and len(messages) == counts['human_messages'] == 35241
    assert counts['human_choices'] == 768
    for row in json_file('supplements.json'):
        if row['role'] == 'system_table':
            actual = table_values[row['file']][row['key']]
        else:
            actual = values[row['file']].get(row['field'], row['source'])
        expected = row['translation']
        if fd_layout and row['role'] == 'omitted_text':
            expected = message_marker(row['file'], True) + expected
        assert actual == expected
        counts[row['role']] += 1
    checkpoint(f"GHP v{summary['version']} 成品回读已核对脚本、姓名、系统表和字库；继续正文及回看原生排字验证，尚未交付。")
    geometry = verify_layout(image, font_blobs, messages.values(), 'horizontal_spacing' in summary['native'], summary['native']['width_evidence'].get('width_reduction', 0), fd_layout)
    (OUT / 'native_layout_proof.json').write_text(json.dumps(geometry, ensure_ascii=False, indent=2), encoding='utf-8')
    report = dict(archive=str(path), archive_sha256=summary['archive_sha256'], title_id=TID, version=summary['version'], payloads=manifest, counts=dict(counts), native_layout=geometry['sampled_layouts'], runtime_tested=False, status='independent_readback_pass')
    (OUT / 'independent_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
