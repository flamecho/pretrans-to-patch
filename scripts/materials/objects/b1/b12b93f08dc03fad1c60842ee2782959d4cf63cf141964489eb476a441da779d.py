"""Audit original/current resources and database candidates before font approval."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_572209b4cf as _ptp_config
from collections import Counter, defaultdict
import io
import re
import sqlite3
import struct
from PIL import Image
from project import *
from inspect_fonts import adapter

def ips_records(raw):
    assert raw[:5] == b'PATCH'
    position = 5
    records = []
    while raw[position:position + 3] != b'EOF':
        offset = int.from_bytes(raw[position:position + 3], 'big') - 256
        size = int.from_bytes(raw[position + 3:position + 5], 'big')
        position += 5
        assert size and offset >= 0
        records.append((offset, raw[position:position + size]))
        position += size
    assert position + 3 == len(raw)
    return records

def main():
    current = load(WORK / 'intake.json')
    raw_main = (WORK / 'original/main.flat').read_bytes()
    fonts = []
    previous = ROOT / _ptp_config.value('input_33a23168db')
    for name in ('FONTMARU', 'FONTKIRO', 'FONTMIN', 'RUBYFILE', 'SOFKEY', 'UNICODE_SJIS'):
        source = WORK / 'original/fonts' / (name + '.bin')
        baseline = WORK / 'baseline/fonts' / (name + '.bin')
        row = {'resource': name, 'original_sha256': file_sha(source), 'baseline_sha256': file_sha(baseline), 'original_bytes': source.stat().st_size, 'baseline_bytes': baseline.stat().st_size, 'identical_to_paranoia_original': file_sha(source) == file_sha(previous / source.name)}
        if name.startswith('FONT'):
            image = Image.open(source)
            row.update(format=image.format, mode=image.mode, size=list(image.size), png_info=image.info, cell=[38, 38])
        fonts.append(row)
    database = next((WORK / 'database').glob('*.sqlite'))
    connection = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)
    donor = defaultdict(list)
    required = set('天地世界王子公主人心冬浦惠童年藤堂树众人')
    total = nonempty = 0
    for ident, source, machine in connection.execute('SELECT id,source,machineTrans FROM artificialtrans'):
        total += 1
        text = json.loads(machine or '{}').get('rengong')
        if not isinstance(text, str) or not text.strip():
            continue
        nonempty += 1
        required.update((c for c in text if 13312 <= ord(c) <= 40959 or 63744 <= ord(c) <= 64255))
        donor[re.sub('\\s+', '', source or '')].append({'id': ident, 'source': source, 'translation': text})
    connection.close()
    stats = Counter()
    fonts_called = []
    frame_calls = []
    unresolved = []
    candidate_file = WORK / 'database-match-candidates.jsonl'
    fields_file = WORK / 'source-text-fields.jsonl'
    original_entries, scripts = adapter.load_scripts(WORK / 'original')
    with candidate_file.open('w', encoding='utf-8') as matches, fields_file.open('w', encoding='utf-8') as fields:
        for name, (_, original, instructions) in scripts.items():
            baseline = (WORK / 'baseline/scripts' / (name + '.bin')).read_bytes()
            after, error = adapter.disasm(baseline)
            assert error is None and len(after) == len(instructions)
            assert baseline[:16] == original[:16], name
            stats['scripts'] += 1
            slots = dict(adapter.SOURCE_NAME_DEFAULTS)
            for ordinal, (before, changed) in enumerate(zip(instructions, after)):
                off, op, size, ident, args = before
                out_off, out_op, out_size, out_id, _ = changed
                assert (op, ident) == (out_op, out_id), (name, ordinal)
                raw_before = adapter.parse_operand_bytes(original, off, size)
                raw_after = adapter.parse_operand_bytes(baseline, out_off, out_size)
                assert len(raw_before) == len(raw_after)
                stats['instructions'] += 1
                for operand, ((kind, value), (out_kind, out_value)) in enumerate(zip(raw_before, raw_after)):
                    assert kind == out_kind
                    if kind != 3:
                        assert value == out_value, (name, ordinal, operand)
                        stats['unchanged_scalar_operands'] += 1
                        continue
                    source = value.decode('cp932')
                    stats['text_operands'] += 1
                    stats['changed_text_operands'] += value != out_value
                    row = {'script': name, 'ordinal': ordinal, 'source_offset': off, 'baseline_offset': out_off, 'opcode': hex(op), 'id': ident, 'operand': operand, 'source': source, 'baseline_hex': out_value.hex(), 'changed': value != out_value}
                    fields.write(json.dumps(row, ensure_ascii=False) + '\n')
                    if re.search('font(?:maru|kiro|min)', source, re.I):
                        fonts_called.append({**row, 'context': instructions[max(0, ordinal - 3):ordinal + 4]})
                if op == 80:
                    frame_calls.append({'script': name, 'ordinal': ordinal, 'source_offset': off, 'args': args})
                if op in (253, 306) and len(args) >= 2 and (args[0][0] == 6) and (args[1][0] == 3):
                    slots[args[0][1]] = args[1][1]
                if op not in (90, 252, 240, 92):
                    continue
                texts = []
                if op == 92:
                    texts = [(i, value.rpartition(',')[0] or value, []) for i, (kind, value) in enumerate(args) if kind == 3]
                else:
                    refs = [value for kind, value in args[1:] if kind == 6] if op == 252 else []
                    for segment in args[0][1].split('\\c'):
                        texts.append((0, segment, refs))
                for operand, source, refs in texts:
                    visible, spans = adapter.visible_source(source, slots, refs)
                    visible = visible.strip(' \u3000')
                    if not visible:
                        continue
                    candidates = donor.get(re.sub('\\s+', '', visible), [])
                    exact = [c for c in candidates if c['source'] == visible]
                    status = 'exact_source' if exact else 'whitespace_normalized_candidate' if candidates else 'unmatched'
                    stats['display_segments'] += 1
                    stats['database_' + status] += 1
                    row = {'script': name, 'ordinal': ordinal, 'id': ident, 'opcode': hex(op), 'operand': operand, 'source_template': source, 'expanded_source': visible, 'dynamic_spans': spans, 'status': status, 'candidates': exact or candidates, 'review_status': 'candidate only; context and control recovery not yet reviewed'}
                    matches.write(json.dumps(row, ensure_ascii=False) + '\n')
                    if not candidates:
                        unresolved.append(row)
            last = instructions[-1]
            assert original[last[0] + last[2]:] == b'\x00', name
            last = after[-1]
            assert baseline[last[0] + last[2]:] == b'\x00', name
    original_table = adapter.read_unicode_table((WORK / 'original/fonts/UNICODE_SJIS.bin').read_bytes())
    baseline_table = adapter.read_unicode_table((WORK / 'baseline/fonts/UNICODE_SJIS.bin').read_bytes())
    assert baseline_table[:len(original_table)] == original_table
    main_after = bytearray(raw_main)
    writes = ips_records(next((WORK / 'baseline/atmosphere/exefs_patches').rglob('*.ips')).read_bytes())
    for offset, data in writes:
        assert offset + len(data) <= len(main_after)
        main_after[offset:offset + len(data)] = data
    (WORK / 'baseline/main.flat').write_bytes(main_after)
    save(WORK / 'preview-required-han.json', sorted(required))
    save(WORK / 'unmatched-database-candidates.json', unresolved)
    save(WORK / 'font-activation-evidence.json', fonts_called)
    save(WORK / 'frame-source-evidence.json', frame_calls)
    save(REPORT / '资源与译库初盘.json', {'title_id': TITLE, 'build_id': current['main']['build_id'], 'statistics': dict(stats), 'fonts': fonts, 'database': {'rows': total, 'rengong_nonempty': nonempty, 'notice': (WORK / 'database/说明.txt').read_text('utf-8-sig'), 'match_status': 'candidate enumeration only; matching is not completed translation review'}, 'font_tables': {'original_rows': len(original_table), 'baseline_rows': len(baseline_table), 'baseline_extra_aliases': len(baseline_table) - len(original_table)}, 'baseline_code_writes': [{'offset': hex(o), 'before': raw_main[o:o + len(v)].hex(), 'after': v.hex()} for o, v in writes if o < adapter.NATIVE_CODE_SIZE], 'font_calls': fonts_called, 'frames': frame_calls, 'preview_han_preflight_count': len(required), 'full_patch_built': False, 'runtime_tested': False})
    progress(f"已盘点{stats['scripts']}份SCR2脚本、{stats['instructions']}条指令；当前补丁非文本参数与原版一致。译库匹配候选及未匹配项已保存，字体预检按{len(required)}个汉字执行，预览确认前不制作完整补丁。")
    print(json.dumps({'statistics': dict(stats), 'fonts': fonts[:3], 'required_han': len(required), 'unmatched': len(unresolved)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
