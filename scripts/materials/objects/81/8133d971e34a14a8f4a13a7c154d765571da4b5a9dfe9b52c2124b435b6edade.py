raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import importlib.util
import json
import re
import sqlite3
import struct
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_5ad1ff33b7'))
spec = importlib.util.spec_from_file_location('solomon_extract', _ptp_config.value('input_e4d3eba87f'))
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)

def canon(value):
    return re.sub('[\\s\\u3000]+', '', value)

def name_canon(value):
    return canon(value.replace('『リリー』', 'リリー'))

def main():
    db = next((WORK / 'donor').glob('*.sqlite'))
    conn = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)
    donors = [(i, s, json.loads(t).get('rengong', '')) for i, s, t in conn.execute('SELECT id,source,machineTrans FROM artificialtrans')]
    conn.close()
    exact, normalized, name_normalized = (defaultdict(list), defaultdict(list), defaultdict(list))
    for row in donors:
        exact[row[1]].append(row)
        normalized[canon(row[1])].append(row)
        name_normalized[name_canon(row[1])].append(row)
    segments = ex.parse_mess((WORK / 'members/00506_pct_mess.dat').read_bytes())
    results = []
    for i, blob in enumerate(segments):
        original = blob.decode('cp932').strip('\x00')
        merged = ex.merge_lines(original.replace('\r', ''))
        status = 'empty' if not merged else 'developer_test' if ex.is_noise(original) else 'missing'
        candidates = exact.get(merged, [])
        if not candidates:
            candidates = normalized.get(canon(merged), [])
        name_match = False
        if not candidates and '『リリー』' in merged:
            candidates = name_normalized.get(name_canon(merged), [])
            name_match = bool(candidates)
        selected = candidates[0] if len({x[2] for x in candidates}) == 1 else None
        if selected and merged and (status != 'developer_test'):
            status = 'exact_candidate' if selected[1] == merged else 'space_normalized_candidate'
            if name_match:
                status = 'name_marker_candidate_requires_native_check'
        results.append({'kind': 'message', 'index': i, 'source': original, 'source_flat': merged, 'status': status, 'donor_ids': [x[0] for x in candidates], 'target_candidate': selected[2] if selected else None, 'source_rows': len(original.splitlines())})
    names = (WORK / 'members/00002_unnamed.bin').read_bytes()
    n, cols, *types = struct.unpack_from('<4I', names)
    assert cols == 2 and types == [0, 2]
    tablebase = 16
    offs = struct.unpack_from(f'<{n}I', names, tablebase)
    for i, rel in enumerate(offs):
        start = tablebase + 4 * i + rel
        str_rel, integer_rel = struct.unpack_from('<2I', names, start)
        end = names.index(0, start + str_rel)
        text = names[start + str_rel:end].decode('cp932')
        candidates = exact.get(text, []) or normalized.get(canon(text), [])
        results.append({'kind': 'nameplate', 'index': i, 'source': text, 'record_offset': start, 'string_offset': start + str_rel, 'attribute': struct.unpack_from('<I', names, start + 4 + integer_rel)[0] if start + 4 + integer_rel + 4 <= len(names) else None, 'status': 'name_candidate' if candidates else 'needs_direct_translation', 'donor_ids': [x[0] for x in candidates], 'target_candidate': candidates[0][2] if candidates else None})
    (REPORT / 'translation-intake.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    missing = [r for r in results if r['status'] in {'missing', 'needs_direct_translation'}]
    (REPORT / 'translation-missing.json').write_text(json.dumps(missing, ensure_ascii=False, indent=2), encoding='utf-8')
    repertoire = sorted(set(''.join((x['target_candidate'] or x['source'] for x in results))))
    (REPORT / 'candidate-repertoire.txt').write_text(''.join(repertoire), encoding='utf-8')
    print('statuses', Counter((x['status'] for x in results)))
    print('messages first 25', results[:25])
    print('missing', missing[:40], 'total', len(missing))
    print('names', [x['source'] for x in results if x['kind'] == 'nameplate'])
if __name__ == '__main__':
    main()
