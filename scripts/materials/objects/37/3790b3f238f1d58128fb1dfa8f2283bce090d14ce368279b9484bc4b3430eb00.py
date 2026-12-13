"""Title-specific closing inventory and a human-readable soft-break review."""
import _ptp_source_config_06afedc74d as _ptp_config
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'adapters'), _ptp_config.value('input_1e2f477676')]
from audit_sorayume import archive, sora
from night_ns_resources import ResourceReader

def dump(name, value):
    (WORK / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    records = [json.loads(s) for s in (WORK / 'layout_ready/records.jsonl').open(encoding='utf-8')]
    selectors = {(r['script'], r['offset'], r['operand']) for r in records if r['op'] != -1}
    entries, data = archive.load(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
    disabled, live_unplanned = ([], [])
    for entry in entries:
        code = archive.unpack_entry(data, entry)
        rows, error = sora.D.disasm(code)
        assert not error
        blocks = sora.debug_blocks(rows)
        for off, op, size, ident, operands in rows:
            for oi, (kind, text) in enumerate(operands):
                if kind != 3 or not re.search('[ぁ-ヿ一-鿿]', text):
                    continue
                if (entry['name'], off, oi) in selectors or op not in (90, 92, 252, 240, 268):
                    continue
                row = {'script': entry['name'], 'offset': off, 'id': ident, 'opcode': op, 'operand': oi, 'source': text}
                block = next(([a, b] for a, b in blocks if a < off < b), None)
                if block:
                    row.update(classification='disabled_debug_block', debug_boundaries=block)
                    disabled.append(row)
                else:
                    live_unplanned.append(row)
    assert not live_unplanned, live_unplanned
    assert len(disabled) == 114
    dump('final_script_coverage.json', {'status': 'PASS', 'planned_fields': len(selectors), 'remaining_japanese_display_opcode_literals': disabled, 'disabled_counts': dict(Counter((hex(r['opcode']) for r in disabled))), 'unplanned_live_display_literals': live_unplanned, 'runtime_tested': False})
    review, risks = ([], [])
    for row in records:
        if not row['soft_wrap_cuts']:
            continue
        extra = row['op'] == -1
        lines = row['text'].split('\r\n' if extra else '\\n')
        for n, cut in enumerate(row['soft_wrap_cuts']):
            review.append({'selector': [row['script'], row.get('id'), row.get('line')], 'reason': cut['reason'], 'offset': cut['visible_offset'], 'frozen': row['frozen_translation'], 'lines': lines})
        for left, right in zip(lines, lines[1:]):
            if extra:
                left = re.sub('[*@+]', '名', left)
                right = re.sub('[*@+]', '名', right)
            else:
                left = re.sub('%s|@GameFirst', '名', left)
                right = re.sub('%s|@GameFirst', '名', right)
                left = re.sub('@u[0-9A-Fa-f]{6}|@[r0y]|\\\\c', '', left)
                right = re.sub('@u[0-9A-Fa-f]{6}|@[r0y]|\\\\c', '', right)
            if not left or not right:
                continue
            if right[0] in '，。！？、；：）》」』】〕〉］｝,.;:!?%％”’' or left[-1] in '（《「『【〔〈［｛“‘(':
                risks.append({'selector': [row['script'], row.get('id'), row.get('line')], 'left': left, 'right': right})
    assert not risks, risks
    dump('layout_cut_review.json', review)
    phrase = [r for r in review if r['reason'] != 'punctuation']
    with (WORK / 'layout_phrase_review.txt').open('w', encoding='utf-8') as stream:
        for n, row in enumerate(phrase):
            stream.write(f"{n:03d} {row['selector']} " + ' / '.join(row['lines']) + '\n')
    reader = ResourceReader(Path(_ptp_config.value('input_101ea42cb9')), WORK / 'loader_review')
    containers = []
    try:
        files = {name: size for name, (_, size) in reader.entries.items()}
        assert len(files) == 34
        for name in files:
            if not name.endswith('.BIN'):
                continue
            raw = reader.read(name)
            assert raw[:12] == b'LSDARC V.100'
            count = struct.unpack_from('<I', raw, 12)[0]
            cursor, members = (16, [])
            for _ in range(count):
                packed, off, length, stored = struct.unpack_from('<4I', raw, cursor)
                cursor += 16
                end = raw.index(0, cursor)
                member = raw[cursor:end].decode('cp932')
                cursor = end + 1
                members.append({'name': member, 'packed': packed, 'offset': off, 'bytes': length, 'stored': stored})
            assert cursor == len(raw)
            arc_name = name[:-4] + '.ARC'
            arc_offset, arc_size = reader.entries[arc_name]
            assert all((m['offset'] + m['stored'] <= arc_size for m in members))
            for m in members[:3]:
                m['header_hex'] = reader.fs.read(arc_offset + m['offset'], min(16, m['stored'])).hex()
            image_signatures, non_png_headers = (0, [])
            if name in ('BMPDATA.BIN', 'MASKDATA.BIN', 'STANDDATA.BIN'):
                for m in members:
                    assert m['packed'] == 0
                    header = reader.fs.read(arc_offset + m['offset'], min(32, m['bytes']))
                    if header.startswith(b'\x89PNG\r\n\x1a\n'):
                        image_signatures += 1
                    else:
                        if header.startswith(b'\xff\xd8\xff'):
                            kind = 'JPEG image; user-excluded image lettering'
                        elif header.startswith(bytes.fromhex('d0cf11e0a1b11ae1')) and m['name'] == 'THUMBS':
                            kind = 'Windows thumbnail cache compound file; unchanged non-display archive residue'
                        else:
                            raise AssertionError(('unclassified_image_archive_member', name, m, header.hex()))
                        non_png_headers.append({'name': m['name'], 'bytes': m['bytes'], 'header_hex': header.hex(), 'classification': kind})
            containers.append({'index': name, 'index_sha256': hashlib.sha256(raw).hexdigest(), 'members': members, 'count': count, 'png_signatures_checked': image_signatures, 'non_png_headers': non_png_headers})
        roles = {'SCRDATA': 'SCR 2.00 scripts; all 407 parsed and compared', 'FONTDATA': 'two PNG atlases and Unicode/SJIS table; all three rebuilt and verified', 'BMPDATA': 'bitmap resources; image-contained lettering excluded by user', 'STANDDATA': 'standing-character bitmap resources; image-contained lettering excluded by user', 'MASKDATA': 'bitmap/mask resources; image scope excluded', 'BGMDATA': 'BGM media; unchanged', 'WAVDATA': 'voice media; unchanged', 'SEDATA': 'sound-effect media; unchanged', 'VIBRATIONDATA': 'controller vibration tracks; unchanged'}
        for c in containers:
            c['scope_classification'] = roles[c['index'][:-4]]
        dump('romfs_carrier_coverage.json', {'status': 'PASS', 'files': files, 'containers': containers, 'standalone_text': [p for p in files if p.endswith('.dat')], 'native_text_ledger': 'native_translation_ledger.json', 'images_excluded': True, 'no_standalone_unicode_table': not any(('unicode' in p.lower() for p in files)), 'note': 'Archive roles plus complete filename inventory; media samples are signatures only, not OCR or speech review.', 'runtime_tested': False})
    finally:
        reader.close()
    print(json.dumps({'live_unplanned': 0, 'disabled_literals': len(disabled), 'phrase_cuts_for_review': len(phrase), 'romfs_files': len(files), 'containers': [{'name': c['index'], 'count': c['count'], 'png_signatures_checked': c['png_signatures_checked'], 'other_signature_counts': dict(Counter((m['classification'] for m in c['non_png_headers'])))} for c in containers]}, ensure_ascii=False))
if __name__ == '__main__':
    main()
