"""Font cmap preflight and immutable visible-text intake, without rebuilding a patch."""
import _ptp_source_config_f05956ef6e as _ptp_config
from pathlib import Path
import sys
import re
import json
import sqlite3
import hashlib
import struct
from collections import Counter
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools'), _ptp_config.value('input_b7a3228f26')]
from audit_yamiiro import pak, instructions, u16, keyword_records, audit
from inventory_yamiiro_native_ui import inventory
from build_yamiiro_native_ui import apply_ips, TRANSLATIONS
from candidate_metrics import FONTS
from fontTools.ttLib import TTFont
import yamiiro_cz_font as cz

def script_fields(path):
    raw = path.read_bytes()
    directory = pak(raw)
    result = []
    for name, (start, length) in zip(directory['names'], directory['entries']):
        data = raw[start:start + length]
        if name.startswith('_') and (not name.startswith('_varset')) and (name not in ('_varstr', '_keyword')):
            continue
        commands = list(instructions(data))
        for ordinal, (pos, size, op, flag) in enumerate(commands):
            command = data[pos:pos + size]
            if (op, flag) == (36, 3):
                n = u16(command, 10)
                end = 12 + n * 2
                assert command[end:end + 2] == b'\x00\x00'
                value = command[12:end].decode('utf-16le')
                result.append({'member': name, 'instruction': ordinal, 'kind': 'message', 'offset': start + pos, 'text': value, 'page_tail': command[end + 2], 'sha256': hashlib.sha256(value.encode('utf-8')).hexdigest()})
            for marker, kind in ((b'\xc9\x00', 'varstr'), (b'\x00@', 'choice_candidate')):
                cursor = 4
                while True:
                    at = command.find(marker, cursor)
                    if at < 0:
                        break
                    cursor = at + 2
                    if at + 4 > len(command):
                        continue
                    n = u16(command, at + 2)
                    end = at + 4 + n * 2
                    if not 1 <= n <= 900 or end + 2 > len(command) or command[end:end + 2] != b'\x00\x00':
                        continue
                    try:
                        value = command[at + 4:end].decode('utf-16le')
                    except UnicodeDecodeError:
                        continue
                    if '\x00' in value or any((ord(c) < 32 and c not in '\n\r\t' for c in value)):
                        continue
                    if kind == 'varstr' and name != '_varstr':
                        continue
                    if kind == 'choice_candidate' and '$d' not in value:
                        continue
                    result.append({'member': name, 'instruction': ordinal, 'kind': kind, 'offset': start + pos + at, 'text': value})
            if (op, flag) == (126, 1) and name.startswith('_varset'):
                n = u16(command, 10)
                end = 12 + n * 2
                if end + 2 <= len(command) and command[end:end + 2] == b'\x00\x00':
                    value = command[12:end].decode('utf-16le')
                    if '\n' in value:
                        result.append({'member': name, 'instruction': ordinal, 'kind': 'settings_choices', 'text': value})
    for row in keyword_records(raw, directory):
        for field in ('term', 'category', 'description'):
            result.append({'member': '_keyword', 'id': row['id'], 'kind': 'keyword_' + field, 'text': row[field]})
    return result

def voice_fields(path):
    data = cz.member(path, '_voice_param')
    count = struct.unpack_from('<I', data)[0]
    cursor = 8
    records = []
    for index in range(count):
        end = data.index(0, cursor)
        value = data[cursor:end].decode('utf-8')
        records.append({'member': '_voice_param', 'kind': 'voice_name', 'id': index, 'text': value})
        cursor = end + 1
    return records

def visible_chars(values):
    result = set()
    for text in values:
        result.update((c for c in text if ord(c) >= 32 and c not in '\ufeff\u200b'))
    return result
if __name__ == '__main__':
    intake = json.loads((WORK / 'intake.json').read_text('utf-8'))
    out = WORK / 'text_audit'
    out.mkdir(exist_ok=True)
    base_root = WORK / 'baseline/atmosphere/contents/010024F024250000/romfs'
    original = script_fields(WORK / 'resources/SCRIPT.PAK') + voice_fields(WORK / 'resources/PARAM.PAK')
    baseline = script_fields(base_root / 'SCRIPT.PAK') + voice_fields(base_root / 'PARAM.PAK')
    native = inventory(WORK)
    flat = (WORK / 'main.flat').read_bytes()
    patches = list((WORK / 'baseline/atmosphere/exefs_patches').rglob('*.ips'))
    assert len(patches) == 1
    patched = apply_ips(flat, patches[0].read_bytes())
    for row in native:
        at = row['offset']
        row['baseline_text'] = patched[at:patched.index(0, at)].decode('utf-8')
        row['changed_by_baseline'] = row['source'] != row['baseline_text']
    db_path, = (WORK / 'database').glob('*.sqlite')
    with sqlite3.connect(f'file:{db_path.as_posix()}?mode=ro', uri=True) as db:
        db_targets = []
        for source, body in db.execute('SELECT source,machineTrans FROM artificialtrans'):
            value = json.loads(body or '{}').get('rengong')
            if isinstance(value, str) and value.strip():
                db_targets.append(value)
    current = visible_chars([r['text'] for r in baseline] + [r['baseline_text'] for r in native if r['changed_by_baseline']] + ['莉卡'])
    donor = visible_chars(db_targets)
    future_ui = visible_chars(list(TRANSLATIONS.values()))
    required = current | donor | future_ui
    corrupt = [r for r in baseline if '�' in r['text']]
    assert len(corrupt) == 1 and corrupt[0]['member'] == 'rt_victor_ch1_sec3' and (corrupt[0]['instruction'] == 1014)
    source_row, = [r for r in original if r.get('member') == corrupt[0]['member'] and r.get('instruction') == corrupt[0]['instruction'] and (r['kind'] == 'message')]
    assert source_row['text'] == '包囲の穴から私を逃がそうと、ヴィクトルさんは背中を押す。'
    planned = {'member': corrupt[0]['member'], 'instruction': corrupt[0]['instruction'], 'source': source_row['text'], 'baseline': corrupt[0]['text'], 'translation': '维克多先生从包围圈的缺口把我推出去，想让我逃走。', 'provenance': '本次直接补正；旧补丁和译库同一处UTF-8替代字符乱码。按私=我，仅修正乱码。', 'status': 'prepared_not_written_to_game_resources'}
    (out / 'planned_text_corrections.json').write_text(json.dumps([planned], ensure_ascii=False, indent=2), encoding='utf-8')
    planned_required = required - {'�'} | visible_chars([planned['translation']])
    info = cz.read_info(cz.member(WORK / 'resources/font_switch_1920/FONT__INFO.PAK', 'info48'))
    original_mapping = {chr(i) for i, value in enumerate(info[5]) if value}
    fonts = {}
    for key, path in FONTS.items():
        with TTFont(path) as font:
            cmap = font.getBestCmap()
            missing = lambda chars: ''.join(sorted((c for c in chars if ord(c) not in cmap or cmap[ord(c)] == '.notdef')))
            fonts[key] = {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'current_corpus_missing': missing(current), 'donor_union_missing': missing(required), 'planned_corpus_missing': missing(planned_required), 'original_mapping_missing': missing(original_mapping), 'cmap_entries': len(cmap), 'family': font['name'].getDebugName(1), 'version': font['name'].getDebugName(5), 'weight': font['OS/2'].usWeightClass}
    for name, value in (('original_fields.json', original), ('baseline_fields.json', baseline), ('native_strings.json', native)):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    (out / 'required_preflight_chars.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    report = {'stage': 'preflight_before_font_approval', 'runtime_tested': False, 'final_visible_corpus_pending': True, 'baseline_fields': dict(Counter((r['kind'] for r in baseline))), 'native_original_strings': len(native), 'native_changed_by_baseline': sum((r['changed_by_baseline'] for r in native)), 'db_target_rows': len(db_targets), 'baseline_corpus_chars': len(current), 'donor_union_chars': len(required), 'original_native_mapping_chars': len(original_mapping), 'fonts': fonts, 'planned_corpus_chars': len(planned_required), 'planned_corrections': [planned], 'limits': 'Conservative corpus includes control-code letters; final supplements and written font lookup require final readback. Full custom-name mapping is assessed separately.'}
    (out / 'font_coverage_preflight.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    audit(WORK, Path(intake['database_zip']))
