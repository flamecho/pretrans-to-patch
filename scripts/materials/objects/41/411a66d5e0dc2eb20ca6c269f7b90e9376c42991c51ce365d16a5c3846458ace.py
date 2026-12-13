"""Inventory visible text and native literal candidates without modifying sources."""
import _ptp_source_config_895dfa7731 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import collections
import csv
import io
import json
import re
import sqlite3
import struct
import UnityPy
from csr_native import parse, rewrite, WORK

def dump(name, value):
    (WORK / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for path in (WORK / 'progress.md', Path(_ptp_config.value('input_d4b30e3baf'))):
        with path.open('a', encoding='utf-8', newline='\n') as out:
            out.write(f'\n- {stamp}《悪役令嬢 NS》{message}\n')

def metadata_literals(data):
    assert struct.unpack_from('<II', data) == (4205910959, 27)
    table, size, pool, poolsize = struct.unpack_from('<IIII', data, 8)
    assert size % 8 == 0
    result = []
    for idx in range(size // 8):
        length, offset = struct.unpack_from('<II', data, table + idx * 8)
        assert offset + length <= poolsize
        raw = data[pool + offset:pool + offset + length]
        result.append({'index': idx, 'text': raw.decode('utf-8'), 'length': length, 'offset': offset})
    return result

def flow(records):
    labels = {r['target']: i for i, r in enumerate(records) if r['op'] == (6, 2)}
    choices = {}
    active = []
    for i, r in enumerate(records):
        if r['op'] == (4, 16):
            active = []
        if r['op'] == (4, 17):
            active.append(labels[r['target']])
        if r['op'] == (4, 18):
            assert active
            choices[i] = active[:]
    edges = {}
    for i, r in enumerate(records):
        op = r['op']
        nxt = [i + 1] if i + 1 < len(records) else []
        if op == (1, 2):
            targets = []
        elif op == (1, 0):
            targets = [labels[r['target']]]
        elif op == (7, 2):
            targets = [labels[r['target']]] + nxt
        elif op == (4, 18):
            targets = choices[i]
        elif op in ((1, 1), (1, 3)):
            raise ValueError('unhandled subroutine')
        else:
            targets = nxt
        edges[i] = targets
    states = collections.defaultdict(set)
    states[0].add(None)
    todo = [0]
    while todo:
        i = todo.pop()
        r = records[i]
        names = {r['name_id']} if r['op'] == (6, 0) else states[i]
        for j in edges[i]:
            before = len(states[j])
            states[j] |= names
            if len(states[j]) != before:
                todo.append(j)
    return (states, edges)

def clean_source(text):
    return text.replace('\x01\u3000', '').replace('\x01', '').strip('\u3000 ')

def main():
    meta = metadata_literals((WORK / 'romfs/Data/Managed/Metadata/global-metadata.dat').read_bytes())
    japanese = re.compile('[\u3040-ヿ㐀-鿿]')
    dump('metadata_literals.json', meta)
    candidates = [r for r in meta if japanese.search(r['text'])]
    dump('metadata_japanese_candidates.json', candidates)
    print('metadata Japanese', len(candidates))
    for r in candidates:
        if len(r['text']) < 200:
            print(r['index'], repr(r['text']))
    ui = []
    files = []
    for path in sorted((WORK / 'romfs/Data').glob('*')):
        if path.is_file() and path.suffix in ('.assets', ''):
            files.append(path)
    files.extend(sorted((WORK / 'romfs/Data/StreamingAssets/prefab').glob('*.jp')))
    unreadable = []
    for path in files:
        try:
            env = UnityPy.load(str(path))
        except Exception:
            continue
        owners = {o.path_id: o.read_typetree().get('m_Name') for o in env.objects if o.type.name == 'GameObject'}
        for obj in env.objects:
            if obj.type.name not in ('MonoBehaviour', 'TextAsset'):
                continue
            try:
                tree = obj.read_typetree()
            except (ValueError, TypeError) as exc:
                unreadable.append({'file': path.relative_to(WORK / 'romfs').as_posix(), 'path_id': obj.path_id, 'type': obj.type.name, 'error': str(exc), 'raw': obj.get_raw_data().hex()})
                continue

            def walk(value, keys=()):
                if isinstance(value, dict):
                    for k, v in value.items():
                        yield from walk(v, keys + (k,))
                elif isinstance(value, list):
                    for i, v in enumerate(value):
                        yield from walk(v, keys + (str(i),))
                elif isinstance(value, str) and japanese.search(value):
                    yield (keys, value)
            for keys, text in walk(tree):
                ui.append({'file': path.relative_to(WORK / 'romfs').as_posix(), 'serialized_file': obj.assets_file.name, 'path_id': obj.path_id, 'game_object': owners.get(tree.get('m_GameObject', {}).get('m_PathID')), 'field': list(keys), 'text': text})
    dump('ui_all_string_candidates.json', ui)
    dump('ui_unreadable_objects.json', unreadable)
    db = sqlite3.connect(f"file:{(WORK / 'translation.sqlite').as_posix()}?mode=ro", uri=True)
    exact = collections.defaultdict(set)
    norm = collections.defaultdict(set)
    for source, raw in db.execute('select source,machineTrans from artificialtrans'):
        target = json.loads(raw or '{}').get('rengong')
        if target:
            exact[source].add(target)
            norm[re.sub('[ \t\u3000]', '', source)].add(target)
    ledger = []
    stats = collections.Counter()
    conflicts = []
    for path in sorted((WORK / 'romfs/Data/StreamingAssets/csr').glob('*.CSR')):
        records, labels = parse(path.read_bytes())
        states, edges = flow(records)
        for r in records:
            if 'text' not in r:
                continue
            name = None
            if r['op'] in ((6, 1), (6, 3)):
                possible = states[r['index']]
                if len(possible) != 1 or None in possible:
                    conflicts.append([path.name, r['index'], sorted(possible, key=str)])
                else:
                    name = next(iter(possible))
            source = clean_source(r['text'])
            if name not in (None, 0, 97, 98):
                source = '「' + source + '」' if r['op'] == (6, 1) else '（' + source + '）'
            targets = exact.get(source)
            mode = 'exact'
            if not targets:
                targets = norm.get(re.sub('[ \t\u3000]', '', source))
                mode = 'whitespace_candidate'
            if not targets:
                targets = set()
                mode = 'missing'
            if len(targets) > 1:
                mode = 'ambiguous'
            stats[mode] += 1
            ledger.append({'file': path.name, 'index': r['index'], 'offset': r['offset'], 'op': list(r['op']), 'name_id': name, 'native_source': r['text'], 'source': source, 'match': mode, 'target_candidates': sorted(targets)})
    dump('strict_text_ledger_candidates.json', ledger)
    dump('strict_intake_summary.json', {'files': 25, 'display_texts': len(ledger), 'matching': dict(stats), 'flow_name_conflicts': conflicts, 'ui_candidates': len(ui), 'metadata_japanese_candidates': len(candidates), 'runtime_tested': False})
    print('strict', len(ledger), dict(stats), 'name conflicts', conflicts[:10], 'ui', len(ui))
    progress(f"{_ptp_config.value('text_data_093c718bb1')}")
if __name__ == '__main__':
    main()
