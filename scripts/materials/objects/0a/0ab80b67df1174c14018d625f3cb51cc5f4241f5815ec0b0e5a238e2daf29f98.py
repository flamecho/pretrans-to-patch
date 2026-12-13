"""Join donor pages to actual owning instructions; do not write game resources."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import sys
import unicodedata
from script_native import parse, W
sys.path.insert(0, _ptp_config.value('input_913d8777f2'))
from garnet_extract import parse_ops, clean, _is_title_card, MEMO, SKIP_IDS
OUT = W / 'translation'
OUT.mkdir(exist_ok=True)

def dump(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def norm(text):
    return re.sub('\\s+', '', text).replace('#Name[1]', '美紅')

def collect_legacy_groups(data):
    """Exact legacy ordering, but bind payloads to true object offsets."""
    ops = parse_ops(data)
    groups, current, options = ([], [], [])
    box = False

    def entry(op):
        assert len(op['recs']) == 1
        return dict(field=op['off'] + 4 + 12 * op['slots'], source=op['recs'][0])

    def flush():
        if current:
            source = ''.join((clean(r['source'], '美紅') for r in current)).strip()
            if source:
                groups.append(dict(kind='body', source=source, records=list(current), memo=source in MEMO))
            current.clear()
    for i, op in enumerate(ops):
        cmd, slots, recs = (op['cmd'], op['slots'], op['recs'])
        if _is_title_card(ops, i):
            flush()
            groups.append(dict(kind='title', source=clean(recs[0], '美紅'), records=[entry(op)]))
            box = False
            continue
        if cmd == 212:
            flush()
            options.clear()
            box = True
            continue
        if cmd in (231, 236) and slots == 2 and (len(recs) == 1):
            flush()
            if clean(recs[0], '美紅'):
                options.append(dict(kind='choice', source=clean(recs[0], '美紅'), records=[entry(op)]))
            box = False
            continue
        if cmd == 230 or (cmd == 51 and recs and (recs[0] == 'select')):
            groups.extend(options)
            options.clear()
            box = False
            continue
        if cmd in (210, 211, 231) and slots == 1 and (len(recs) == 1):
            if box and cmd == 210:
                box = False
                continue
            box = False
            current.append(entry(op))
            if cmd in (211, 231):
                flush()
            continue
        box = False
    flush()
    groups.extend(options)
    return groups

def main():
    db = json.loads((W / 'intake/database_rows.json').read_text(encoding='utf8'))
    exact, normalized = (defaultdict(list), defaultdict(list))
    for row in db:
        if isinstance(row['target'], str) and row['target']:
            exact[row['source']].append(row)
            normalized[norm(row['source'])].append(row)
    corpus = []
    unknown = defaultdict(list)
    counts = Counter()
    for path in sorted((W / 'data0').glob('*.stcm2')):
        fid = int(path.stem)
        data = path.read_bytes()
        native, _ = parse(data)
        owners = {field['offset']: command for command in native for field in command['fields']}
        used = set()
        for group in collect_legacy_groups(data):
            for record in group['records']:
                command = owners[record['field']]
                record.update(command=command['offset'], opcode=command['op'])
                if command['op'] not in (210, 216, 231):
                    assert re.fullmatch('[A-Za-z0-9_]+', record['source']), (fid, record)
                    group['kind'] = 'legacy_internal_resource_false_positive'
                assert record['field'] not in used
                used.add(record['field'])
            group.update(script=fid, debug=fid in SKIP_IDS)
            corpus.append(group)
        for command in native:
            for field in command['fields']:
                if field['offset'] in used:
                    continue
                source = field['raw'].split(b'\x00')[0].decode('cp932')
                if not source or not all((c.isprintable() or c in '\r\n\t' for c in source)):
                    continue
                op = command['op']
                if op in (210, 212, 471, 216, 231):
                    if source == '\uf8f3' * 4:
                        continue
                    role = {210: 'body_or_memo_extra', 212: 'nameplate', 471: 'default_name', 216: 'title', 231: 'choice'}[op]
                    corpus.append(dict(script=fid, kind=role, source=source, debug=fid in SKIP_IDS, records=[dict(field=field['offset'], source=source, command=command['offset'], opcode=op)]))
        print('collected', fid, len(corpus), flush=True) if fid % 100 == 0 else None
    for group in corpus:
        source = group['source']
        if group['kind'] == 'legacy_internal_resource_false_positive':
            group.update(target=source, provenance='internal_resource_preserved')
            group['id'] = f"{group['script']:04d}:{group['records'][0]['field']:08x}"
            counts[group['kind'], group['provenance']] += 1
            continue
        candidates = exact.get(source)
        match = 'database_exact'
        if not candidates:
            candidates = normalized.get(norm(source))
            match = 'database_normalized'
        targets = list(dict.fromkeys((row['target'] for row in candidates or [])))
        assert len(targets) <= 1, (source, targets)
        if targets:
            group.update(target=targets[0], provenance=match, donor_ids=[row['id'] for row in candidates])
        elif not re.search('[\u3040-鿿]', source):
            group.update(target=source, provenance='native_nonlinguistic_or_macro')
        else:
            group.update(target=None, provenance='needs_direct_translation')
            unknown[group['kind']].append(source)
        group['id'] = f"{group['script']:04d}:{group['records'][0]['field']:08x}"
        counts[group['kind'], group['provenance']] += 1
    dump('corpus_candidates.json', corpus)
    dump('missing_translations.json', {key: list(dict.fromkeys(values)) for key, values in unknown.items()})
    summary = dict(groups=len(corpus), counts={str(key): value for key, value in counts.items()}, unique_unmatched={key: len(set(values)) for key, values in unknown.items()}, legacy_scanner_used_only_for_donor_grouping=True, true_owning_header_4_u32=True, old_command_names_shifted=True, formal_patch_built=False)
    dump('corpus_intake.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
