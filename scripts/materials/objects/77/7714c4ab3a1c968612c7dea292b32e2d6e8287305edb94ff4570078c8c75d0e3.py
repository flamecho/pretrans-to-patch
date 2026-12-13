"""Wind-only typed tables, donor candidates, native-font identity and code leads."""
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import sqlite3
import struct
import sys
from resume_intake import WORK, REPORT, typed_rows, save, progress, SKILL

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

def strings(blob):
    rows = []
    for match in re.finditer(b'[\\x20-\\x7e\\x80-\\xff]{4,}', blob):
        try:
            text = match.group().decode('cp932')
        except UnicodeDecodeError:
            continue
        if re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', text):
            rows.append({'offset': match.start(), 'text': text})
    return rows

def main():
    inventory = json.loads((REPORT / 'resource-inventory.json').read_text(encoding='utf-8'))['entries']
    data = (WORK / 'original/PSP_GAME/USRDIR/DATA.DAT').read_bytes()
    table_data = {}
    for row in inventory[:15]:
        off, size = (row['offset'], row['size'])
        types, values = typed_rows(data[off:off + size])
        table_data[row['index']] = {'types': types, 'rows': values, 'sha256': row['sha256']}
    save('native-typed-tables.json', table_data)
    common = next((x for x in inventory if x['name'] == 'data/cmn/w/cmn.pak'))
    blob = data[common['offset']:common['offset'] + common['size']]
    count = struct.unpack_from('<I', blob)[0]
    offsets = struct.unpack_from(f'<{count}I', blob, 4)
    sizes = struct.unpack_from(f'<{count}I', blob, 4 + count * 4)
    common_out = WORK / 'common'
    common_out.mkdir(exist_ok=True)
    pak_rows = []
    for i, (relative, size) in enumerate(zip(offsets, sizes)):
        absolute = relative + 4 * (i + 1)
        assert 4 + count * 8 <= absolute <= absolute + size <= len(blob)
        part = blob[absolute:absolute + size]
        target = common_out / f'{i:02}.bin'
        if target.exists():
            assert target.read_bytes() == part
        else:
            target.write_bytes(part)
        earth = Path(_ptp_config.value('input_89eab91f24')) / target.name
        pak_rows.append({'index': i, 'offset': absolute, 'size': size, 'magic': part[:32].hex(), 'sha256': digest(part), 'identical_to_earth_original': earth.exists() and earth.read_bytes() == part})
    save('common-pak-inventory.json', {'archive_index': common['index'], 'rows': pak_rows})
    spec = importlib.util.spec_from_file_location('solomon_extract', SKILL / 'scripts/solomon_extract.py')
    extractor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(extractor)
    message = next((x for x in inventory if x['name'].endswith('/pct_mess.dat')))
    pool = data[message['offset']:message['offset'] + message['size']]
    segments = extractor.parse_mess(pool)
    conn = sqlite3.connect(next((WORK / 'donor').glob('*.sqlite')).as_uri() + '?mode=ro', uri=True)
    donors = [(i, source, json.loads(target).get('rengong', '')) for i, source, target in conn.execute('SELECT id,source,machineTrans FROM artificialtrans')]
    conn.close()
    canon = lambda s: re.sub('[\\s\\u3000]+', '', s)
    name_canon = lambda s: canon(s.replace('『リリー』', 'リリー'))
    indexes = [defaultdict(list) for _ in range(3)]
    for row in donors:
        if not row[2]:
            continue
        for index, key in zip(indexes, (row[1], canon(row[1]), name_canon(row[1]))):
            index[key].append(row)
    ledger = []
    for i, segment in enumerate(segments):
        raw = segment.decode('cp932').strip('\x00')
        flat = extractor.merge_lines(raw.replace('\r', ''))
        status = 'empty' if not flat else 'developer_test' if extractor.is_noise(raw) else 'missing'
        candidates = []
        match_type = None
        if status == 'missing':
            for match_type, index, key in zip(('exact_candidate', 'space_candidate', 'dynamic_name_candidate'), indexes, (flat, canon(flat), name_canon(flat))):
                candidates = index.get(key, [])
                if candidates:
                    break
            if candidates:
                status = match_type if len({x[2] for x in candidates}) == 1 else 'conflicting_candidates'
        ledger.append({'kind': 'message', 'index': i, 'source': raw, 'source_flat': flat, 'source_rows': raw.count('\n') + 1, 'status': status, 'donor_ids': [x[0] for x in candidates], 'target_candidate': candidates[0][2] if candidates and status != 'conflicting_candidates' else None, 'dynamic_source_tokens': re.findall('『リリー』', flat)})
    for i, row in enumerate(table_data[2]['rows']):
        text = row[0]
        candidates = indexes[0].get(text) or indexes[1].get(canon(text), [])
        ledger.append({'kind': 'shared_visible_candidate', 'index': i, 'source': text, 'attribute': row[1], 'status': 'shared_donor_candidate' if candidates else 'needs_direct_translation', 'donor_ids': [x[0] for x in candidates], 'target_candidate': candidates[0][2] if candidates else None})
    save('translation-intake.json', ledger)
    missing = [x for x in ledger if x['status'] in ('missing', 'needs_direct_translation', 'conflicting_candidates')]
    save('translation-missing.json', missing)
    all_candidates = ''.join((row['target_candidate'] or row['source'] for row in ledger))
    native_map = (common_out / '01.bin').read_bytes().decode('cp932').replace('\n', '').rstrip('\x00')
    repertoire = set(all_candidates) | set(native_map)
    repertoire.difference_update('\r\n\t')
    (REPORT / 'candidate-repertoire.txt').write_text(''.join(sorted(repertoire)), encoding='utf-8')
    elf = (WORK / 'original/EBOOT.elf').read_bytes()
    elf_strings = strings(elf)
    save('executable-strings.json', elf_strings)
    earth_elf = Path(_ptp_config.value('input_33cb3875a2')).read_bytes()
    functions = {}
    for name, address in (('font_init', 94596), ('main_lookup', 230116), ('font_upload', 230960), ('font_draw', 235056), ('text_metrics', 392468), ('body_setup', 74804)):
        pattern = earth_elf[192 + address:192 + address + 64]
        matches = [m.start() for m in re.finditer(re.escape(pattern), elf)]
        functions[name] = {'earth_address': hex(address), 'wind_file_matches_64_bytes': [hex(x) for x in matches]}
    save('native-code-leads.json', functions)
    summary = {'message_slots': len(segments), 'statuses': dict(Counter((x['status'] for x in ledger))), 'candidate_repertoire_with_native_input_map': len(repertoire), 'common_font_members': pak_rows[:4], 'native_map_count': len(native_map), 'shared_rows': len(table_data[2]['rows']), 'donor_provenance': 'DeepSeek-V4.1-Flash, unproofread machine translation; field rengong is not evidence of human proofreading', 'donor_license': 'CC BY-NC-ND 4.0; local private adaptation, retain provenance/license; no authorization to publish adaptations inferred', 'runtime_tested': False}
    save('intake-summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print('native leads', functions)
    print('missing messages', [(x['index'], x['source'][:90]) for x in missing if x['kind'] == 'message'][:30])
    print('shared', [(i, x[0]) for i, x in enumerate(table_data[2]['rows'])])
    progress(f"重提取{len(segments)}条消息槽、{len(table_data[2]['rows'])}行公共显示/参数表；译库{len(donors)}条为未校对机翻，候选来源已记录；字库PAK逐成员已提取并比对原版地之章，待实际样本预览。")
if __name__ == '__main__':
    main()
