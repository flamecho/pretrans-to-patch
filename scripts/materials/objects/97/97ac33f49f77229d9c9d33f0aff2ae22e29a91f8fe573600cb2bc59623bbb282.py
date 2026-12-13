# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract the Japanese CMsg and text choices by resolving native ID/JA/EN tables."""
from pathlib import Path
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import re
import unicodedata
import UnityPy
STYLE_TAG = re.compile('</?style(?:\\s*=\\s*(?:"[^"]*"|\\\'[^\\\']*\\\'|[^\\s>]+))?\\s*>', re.IGNORECASE)

def fullscreen_pages(seq, rows):
    """Follow forward branch paths while Fullscreen retains its previous text."""
    labels = {d['labelText']: i for i, (cls, d) in enumerate(seq) if cls == 'LabelScriptLine'}
    pages = set()
    for start, (cls, d) in enumerate(seq):
        if cls != 'CMsgModeSet' or d['Param']['value'][0]['value'] != 'FULL':
            continue
        pending = [(start + 1, (), ())]
        seen = set()
        while pending:
            index, page, conditions = pending.pop()
            state = (index, page, conditions)
            if state in seen:
                continue
            seen.add(state)
            if len(seen) > 10000:
                raise ValueError('Unexpected fullscreen control-flow cycle')
            if index >= len(seq):
                if page:
                    pages.add(page)
                continue
            cls, d = seq[index]
            if cls in ('CMsgModeSet', 'CFileJump'):
                if page:
                    pages.add(page)
                continue
            if cls == 'CNovelMsgClear':
                if page:
                    pages.add(page)
                page = ()
            elif cls == 'CMsg':
                assert index in rows and rows[index]['mode'] == 'FULL'
                page = page + (index,)
            elif cls in ('CJump', 'CNormalJump', 'CFlagGlobalJump'):
                params = [p['value'] for p in d['Param']['value']]
                target = params[-1]
                assert target in labels, target
                dest = labels[target]
                assert dest > index, ('Backward fullscreen jump', index, dest)
                if cls in ('CJump', 'CNormalJump'):
                    pending.append((dest, page, conditions))
                    continue
                assert len(params) == 3 and params[1] in ('ON', 'OFF'), params
                predicate = params[0]
                want = params[1] == 'ON'
                known = dict(conditions)
                for take in (False, True):
                    value = want if take else not want
                    if predicate in known and known[predicate] != value:
                        continue
                    bound = dict(known)
                    bound[predicate] = value
                    pending.append((dest if take else index + 1, page, tuple(sorted(bound.items()))))
                continue
            elif 'Jump' in cls and page:
                raise ValueError('Unverified fullscreen branch ' + cls)
            pending.append((index + 1, page, conditions))
    expected = {i for i, r in rows.items() if r['mode'] == 'FULL' and r['kind'] == 'CMsg'}
    assert {i for p in pages for i in p} == expected, ('Fullscreen coverage', expected - {i for p in pages for i in p})
    return sorted(pages)

def text_tables(root):
    tables = []
    for a in json.loads((root / 'native_string_arrays.json').read_text('utf-8')):
        v = a['text_values']
        if not all((str(i) in v for i in range(a['size']))):
            continue
        triples = [(v[str(i)], v[str(i + 1)], v[str(i + 2)]) for i in range(0, a['size'], 3)]
        if a['pc'] != 30422020 and sum((bool(re.fullmatch('[A-Za-z0-9_]+', key)) for key, jp, en in triples)) >= len(triples) * 0.9:
            tables.append((a['pc'], triples))
    return tables

def build(root, output):
    tables = text_tables(root)
    allarrays = json.loads((root / 'native_all_arrays.json').read_text('utf-8'))
    actor_array, = [a for a in allarrays if a['pc'] == 35813324]
    assert actor_array['size'] == 792 and actor_array['filled'] == 792
    actor_names = {str(i // 3): actor_array['values'][str(i)] for i in range(0, 792, 3)}
    merged = defaultdict(set)
    chapters = defaultdict(list)
    for pc, rows in tables:
        chapter = next((re.match('(EV\\d+)_', key)[1] for key, jp, en in rows if re.match('EV\\d+_', key)), None)
        if chapter:
            chapters[chapter].append((pc, {key: jp for key, jp, en in rows}))
        for key, jp, en in rows:
            merged[key].add(jp)
    counts = Counter()
    unresolved = []
    rendered = []
    source_rows = []
    speakers = defaultdict(Counter)
    scripts = []
    macros = Counter()
    alltext = set()
    novel_pages = {}
    for fn in sorted((root / 'verified_scripts').glob('*.bundle')):
        env = UnityPy.load(str(fn))
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            d = obj.read_typetree()
            script = d['m_Name']
            scripts.append(script)
            if script == 'sandbox':
                counts['sandbox_excluded'] += 1
                continue
            refs = {r['rid']: r for r in d['references']['RefIds']}
            seq = []
            for line in d['lines']:
                r = refs[line['rid']]
                cls, dat = (r['type']['class'], r['data'])
                if cls == 'CommandScriptLine':
                    cmd = refs[dat['command']['rid']]
                    cls, dat = (cmd['type']['class'], cmd['data'])
                seq.append((cls, dat))
            mode = 'NORMAL'
            local_rows = {}
            for index, (cls, dat) in enumerate(seq):
                if cls == 'CMsgModeSet':
                    mode = dat['Param']['value'][0]['value']
                    assert mode in ('NORMAL', 'CENTER', 'FULL', 'LEFTCENTER', 'RIGHTCENTER', 'RIGHTBOTTOM')
                if cls not in ('CMsg', 'CSelectSet', 'CSelectSightSet'):
                    continue
                counts[cls] += 1
                actor = None
                if cls == 'CMsg':
                    raw = dat['Text']['value']
                    if ',' not in raw:
                        unresolved.append({'script': script, 'line': index, 'class': cls, 'raw': raw})
                        continue
                    actor, key, *voice_alternates = raw.split(',')
                    counts['voice_alternate_arguments'] += bool(voice_alternates)
                else:
                    params = dat['Param']
                    if isinstance(params, dict):
                        params = params['value']
                    key = params[0]['value']
                vals = merged.get(key, set())
                normalized = defaultdict(list)
                for v in vals:
                    normalized[re.sub('\\s+', '', v)].append(v)
                value = None
                local = chapters.get(script.rsplit('_', 1)[0], [])
                if script == 'EV00_01':
                    local = [(pc, {k: jp for k, jp, en in rows}) for pc, rows in tables if pc == 35902984]
                if script.startswith('EV01_') and local:
                    local = [min(local, key=lambda p: p[0])]
                if local and (not (script.startswith('EV03_') and len(local) > 1)):
                    selected = [lookup[key] for pc, lookup in local if key in lookup]
                    if len(set(selected)) == 1:
                        value = selected[0]
                if value is not None:
                    pass
                elif len(normalized) == 1:
                    value = next(iter(vals))
                elif len(normalized) > 1:
                    pcs = {'EV03_01': 29199080, 'EV03_02': 29543108, 'EV03_03': 29886932}
                    selected = [jp for pc, rs in tables if pc == pcs.get(script) for k, jp, en in rs if k == key]
                    if len(set(selected)) == 1:
                        value = selected[0]
                    else:
                        nearby = []
                        for prevcls, prev in reversed(seq[max(0, index - 8):index]):
                            if prevcls != 'CommentScriptLine':
                                break
                            s = prev.get('commentText', '')
                            if s.startswith(('＠', '◀', '□')):
                                continue
                            nearby.insert(0, s)
                        hint = re.sub('\\s+', '', ''.join(nearby))
                        selected = [v for v in vals if re.sub('\\s+', '', v) == hint]
                        if len(selected) == 1:
                            value = selected[0]
                if value is None:
                    if script == 'EV36_01' and index == 855 and (key == '01') and (not vals):
                        value = key
                        counts['source_missing_key_fallback'] += 1
                if value is None:
                    unresolved.append({'script': script, 'line': index, 'class': cls, 'key': key, 'values': sorted(vals)})
                    continue
                value = STYLE_TAG.sub('', value)
                for macro in re.findall('\\{[^{}]+\\}', value):
                    macros[macro] += 1
                value = value.replace('{GivenName}', 'ヨルカ').replace('{FamilyName}', 'ユールウッド')
                value = value.replace('\r', '').replace('\n', '')
                name = ''
                if actor is not None and int(actor) >= 0 and (mode in ('NORMAL', 'FULL')):
                    assert actor in actor_names, (script, index, actor)
                    name = actor_names[actor].replace('{GivenName}', 'ヨルカ').replace('{FamilyName}', 'ユールウッド')
                    counts['associated_name_tags'] += bool(name)
                if value:
                    visible = name + value
                    if name and mode == 'FULL':
                        visible = f'{name}: “{value}” '
                    rendered.append(visible)
                    row = {'script': script, 'line': index, 'kind': cls, 'actor': actor, 'name': name, 'key': key, 'text': value, 'mode': mode, 'rendered': visible}
                    source_rows.append(row)
                    local_rows[index] = row
                    counts['resolved_' + cls] += 1
                for prevcls, prev in reversed(seq[max(0, index - 7):index]):
                    if prevcls != 'CommentScriptLine':
                        break
                    s = prev.get('commentText', '')
                    if actor is not None and s.startswith('＠'):
                        speakers[actor][s[1:]] += 1
            novel_pages[script] = fullscreen_pages(seq, local_rows)
    rendered = []
    layout = []
    emitted = set()
    by_source = {(r['script'], r['line']): r for r in source_rows}
    page_starts = defaultdict(list)
    for script, pages in novel_pages.items():
        for page in pages:
            page_starts[script, page[0]].append(page)
    for row in source_rows:
        key = (row['script'], row['line'])
        if row['mode'] != 'FULL' or row['kind'] != 'CMsg':
            rendered.append(row['rendered'])
            continue
        for page in page_starts.get(key, []):
            segments = []
            for index in page:
                rendered.append(by_source[row['script'], index]['rendered'])
                segments.append(len(rendered))
                emitted.add((row['script'], index))
                counts['fullscreen_segment_output_rows'] += 1
            if len(page) > 1:
                rendered.append(''.join((rendered[n - 1] for n in segments)))
                layout.append({'script': row['script'], 'sources': list(page), 'segments': segments, 'merged': len(rendered)})
                counts['fullscreen_merged_pages'] += 1
    assert emitted == {(r['script'], r['line']) for r in source_rows if r['mode'] == 'FULL' and r['kind'] == 'CMsg'}
    root.joinpath('layout_map.json').write_text(json.dumps({'pages': layout}, ensure_ascii=False, indent=2), encoding='utf-8')
    root.joinpath('extraction_rows.json').write_text(json.dumps(source_rows, ensure_ascii=False, indent=2), encoding='utf-8')
    report = {'counts': dict(counts), 'native_tables': len(tables), 'unique_text_ids': len(merged), 'scripts': sorted(scripts), 'speaker_hints': {k: dict(v) for k, v in speakers.items()}, 'macros': dict(macros), 'unresolved': unresolved, 'lines': len(rendered)}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('\n'.join(rendered) + '\n', encoding='utf-8-sig', newline='\n')
    report['sha256'] = hashlib.sha256(output.read_bytes()).hexdigest()
    root.joinpath('extraction_summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('speaker_hints', 'scripts', 'unresolved')}, ensure_ascii=False))
    print('UNRESOLVED', len(unresolved), json.dumps(unresolved[:5], ensure_ascii=False))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    ap.add_argument('output', type=Path)
    a = ap.parse_args()
    build(a.root, a.output)
