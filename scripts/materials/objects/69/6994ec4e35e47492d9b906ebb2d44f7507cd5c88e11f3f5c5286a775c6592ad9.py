from pathlib import Path
import collections, json, re, sys
import hashlib, difflib
from extract_oukyuu import Extractor, words, STEMS, ROOT, WORK
from director_support import score, cast_map, member_metadata, cjson

def probe():
    ex = Extractor('姬')
    allm = json.loads((ROOT / 'all_members.json').read_text(encoding='utf-8'))
    print('TEXT CASTS', {k: len(v) for k, v in allm.items()})
    for stem, ms in ex.members.items():
        tables = {m['name']: m['text'] for m in ms if m['name'] in ('yobinaData', 'basyoData', 'serihuNameData', 'adanaEventData')}
        if tables:
            print('TABLES', stem, tables)
        multi = []
        flags = collections.defaultdict(list)
        missing = []
        for m in ms:
            if not m['name'].startswith('serihu_'):
                continue
            data = ex.idx[stem].get(m['name'].replace('serihu_', 'data_', 1).lower())
            if not data:
                missing.append((m['name'], len(m['text'].split('\r'))))
                continue
            sl = m['text'].split('\r')
            for n, line in enumerate(data['text'].split('\r'), 1):
                dw = words(line)
                raw = sl[n - 1] if n <= len(sl) else ''
                if not dw or dw[0] not in set(ex.names) | {'Me', 'Who', 'Togaki'}:
                    continue
                w = words(raw)
                if len(w) > 3:
                    multi.append((m['name'], n, line, raw))
                if len(dw) > 1 and dw[1] != '0':
                    flags[dw[1]].append((m['name'], n, line, raw))
        print('MISSING PAIRS', stem, missing)
        print('MULTI WORDS', stem, multi[:16], 'TOTAL', len(multi))
        print('FLAGS', stem, {k: {'count': len(v), 'examples': v[:8]} for k, v in flags.items()})
    inv = (ROOT / 'outer_inventory.txt').read_text(encoding='utf-8-sig')
    paths = re.findall('^Path = (.+)$', inv, re.M)[1:]
    print('ARCHIVE', len(paths), dict(collections.Counter((Path(p).suffix.lower() for p in paths))))
    print('LINGO', len(list((ROOT / 'lingo').rglob('*.ls'))))

def details():
    ex = Extractor('姬')
    for stem, ms in ex.members.items():
        for m in ms:
            if m['name'].startswith(('serihu_', 'data_', 'dEv')):
                continue
            rows = m['text'].split('\r')
            w = words(rows[0])
            if 'ng' in m['name'].lower() or 'kitaku' in m['name'].lower() or (len(w) >= 3 and w[0] in ('0', '1', '2') and re.search('[ぁ-ヿ]', w[2])):
                print('OTHER TEXT', stem, m['name'], m['text'][:1800])
    for m in ex.members['main']:
        if not m['name'].startswith('serihu_'):
            continue
        data = ex.idx['main'].get(m['name'].replace('serihu_', 'data_', 1).lower())
        if not data:
            continue
        dl = data['text'].split('\r')
        v = [(i + 1, x, dl[i] if i < len(dl) else '') for i, x in enumerate(m['text'].split('\r')) if i < len(dl) and len(words(dl[i])) > 1 and (words(dl[i])[0] in set(ex.names) | {'Me', 'Who', 'Togaki'}) and (words(dl[i])[1] == '1') and (words(x)[-1] != '0')]
        if v:
            print('MAIN FLAG1', m['name'], v)

def other():
    ex = Extractor('姬')
    for stem, ms in ex.members.items():
        cand = [(m['name'], m['text'][:70]) for m in ms if not m['name'].startswith(('serihu_', 'data_', 'dEv')) and re.search('[ぁ-ヿ]', m['text']) and (not re.search('[gG][a-zA-Z]+\\[', m['text']))]
        print('NONPAIRED', stem, cand)
    for name in ('sisatuSerihuData', 'sisatuKaerouOkData', 'sisatuUkeOkData'):
        print('INSPECTION', name, ex.get('sisatu', name)['text'])
    print('INVENTORY', json.loads((ROOT / 'director_inventory.json').read_text(encoding='utf-8'))[:2])

def score_probe():
    for stem in ('main', 'mEvent', 'sisatu', 'deto', 'prologue', 'ending'):
        s = score(stem)
        cm = cast_map(stem)
        meta = member_metadata(stem)
        mc = cjson(next((ROOT / 'decompiled' / stem / 'chunks').glob('MCsL*')))
        sp = [p for f in s['frames'] for p in f['sprites']]
        print('SCORE', stem, 'frames', len(s['frames']), s['nframes'], 'sprites', len(sp), 'sample', sp[:4], 'mappedtypes', dict(collections.Counter((meta.get(cm.get((p['lib'], p['member'])), {}).get('type') for p in sp))), 'maplibs', dict(collections.Counter((k[0] for k in cm))), 'MC', mc)
        ts = []
        for f in s['frames']:
            glyph = [{**p, 'name': meta[cm[p['lib'], p['member']]]['name']} for p in f['sprites'] if meta.get(cm.get((p['lib'], p['member'])), {}).get('type') == 3]
            if glyph:
                ts.append({'frame': f['n'], 'text': glyph})
        (WORK / f'score_visible_{stem}.json').write_text(json.dumps(ts, ensure_ascii=False, indent=2), encoding='utf-8')
        print('GLYPH FRAMES', stem, len(ts), ts[:3])

def references():
    ex = Extractor('姬')
    cm = cast_map('mEvent')
    active = {(p['lib'], p['member']) for f in score('mEvent')['frames'] for p in f['sprites']}
    print('SHORT GLYPHS', [(m['name'], m['cast'], [k for k, v in cm.items() if v == m['cast']], m['text'], any((k in active for k, v in cm.items() if v == m['cast']))) for m in ex.members['mEvent'] if len(m['text']) < 5])
    for p in (ROOT / 'lingo').rglob('*.ls'):
        s = p.read_text(encoding='utf-8')
        if 'member(gevtyusentakusi)' in s:
            print('CHOICE SCRIPT', p.relative_to(ROOT / 'lingo'), s[:1800])
    print('OPTION WIDE', [(k, m['name'], n, w) for k, ms in ex.members.items() for m in ms if re.match('ev\\d+sen|senSyou|senSekyo', m['name']) for n, x in enumerate(m['text'].split('\r'), 1) if len((w := words(x))) > 2][:40])
    print('DIRECT DISPLAY', [(str(p.relative_to(ROOT / 'lingo')), n, x) for p in (ROOT / 'lingo').rglob('*.ls') for n, x in enumerate(p.read_text(encoding='utf-8').splitlines(), 1) if re.search('(moji|serihu) = "|hukiSerihu.*text = "|hukimojion\\("', x)])

def verify():
    ex = Extractor('姬').run()
    text = WORK.parent / '提取结果/[PC-JP]王宮夜想曲.txt'
    assert text.read_text(encoding='utf-8-sig').splitlines() == ex.rows
    b = text.read_bytes()
    assert b.startswith(b'\xef\xbb\xbf') and b'\r' not in b and (b'\x00' not in b)
    expected = set()
    choices = {}
    unaccounted = []
    pairs = 0
    for stem, ms in ex.members.items():
        for m in ms:
            if re.match('ev\\d+sen|senSyou|senSekyo', m['name']):
                choices[stem, m['name']] = len(m['text'].split('\r'))
            if not m['name'].startswith('serihu_'):
                continue
            data = ex.idx[stem].get(m['name'].replace('serihu_', 'data_', 1).lower())
            if data:
                pairs += 1
            for n, line in enumerate(m['text'].split('\r'), 1):
                w = words(line)
                if len(w) < 3 or w[2] in ('0', 'CA'):
                    continue
                key = (stem, m['name'], n)
                expected.add(key)
                if key not in ex.used:
                    audit = next((a for a in ex.audit if (a['file'], a['member'], a['record']) == key), None)
                    if not audit:
                        unaccounted.append(key)
    assert not unaccounted, unaccounted
    used_choices = {(k, m) for k, m, n in ex.options}
    missing_choices = [k for k in choices if k not in used_choices]
    assert not missing_choices, missing_choices
    quoted = []
    for stem, ms in ex.members.items():
        for m in ms:
            if not m['name'].startswith('serihu_'):
                continue
            for n, line in enumerate(m['text'].split('\r'), 1):
                w = words(line)
                if len(w) >= 3 and w[0] == '0' and w[2].startswith('「'):
                    quoted.append((stem, m['name'], n, line))
    report = {'rows': len(ex.rows), 'sha256': hashlib.sha256(b).hexdigest(), 'types': dict(ex.stats), 'paired_tables': pairs, 'source_literal_records': len(expected), 'unaccounted': unaccounted, 'choice_tables': len(choices), 'missing_choice_tables': missing_choices, 'wrapped_literal_quotes': quoted, 'exceptions': ex.audit, 'ascii': [{'line': i, 'text': t, 'source': ex.map[i - 1]} for i, t in enumerate(ex.rows, 1) if re.search('[\\x20-\\x7e]', t)], 'long_lines': [{'line': i, 'length': len(t), 'source': ex.map[i - 1]} for i, t in enumerate(ex.rows, 1) if len(t) > 200], 'unbalanced': [{'line': i, 'text': t, 'source': ex.map[i - 1]} for i, t in enumerate(ex.rows, 1) if any((t.count(a) != t.count(z) for a, z in [('「', '」'), ('（', '）')]))]}
    (WORK / 'final_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('VERIFY', {k: v for k, v in report.items() if k not in ('ascii', 'unbalanced', 'long_lines', 'exceptions')})
    print('ASCII', len(report['ascii']), dict(collections.Counter((a['source'].get('speaker') for a in report['ascii']))))
    print('UNBALANCED', len(report['unbalanced']), report['unbalanced'][:8])
    print('LONG', len(report['long_lines']))
    print('EXCEPTIONS', ex.audit)

def macros():
    ex = Extractor('姬').run()
    groups = collections.defaultdict(list)
    for m, t in zip(ex.map, ex.rows):
        if m.get('context') or m.get('place'):
            groups[m['file'], m['member']].append((m, t))
    for k, v in groups.items():
        if re.fullmatch('serihu_ev\\d+', k[1]) or re.match('serihu_(?:hou|deto|dousiyou|syou|sekyo|kyou)(?:kan|wm|end)?[1-6]', k[1], re.I):
            continue
        print('GENERIC MACROS', k, 'speakers', sorted(set((m.get('speaker', '') for m, t in v))), 'contexts', sorted(set((m.get('context') or '' for m, t in v))), 'places', sorted(set((m.get('place') or 0 for m, t in v))), 'example', v[0][1])

def postcheck():
    rows = (WORK.parent / '提取结果/[PC-JP]王宮夜想曲.txt').read_text(encoding='utf-8-sig').splitlines()
    sm = json.loads((WORK / 'source_map.json').read_text(encoding='utf-8'))
    audit = json.loads((WORK / 'final_audit.json').read_text(encoding='utf-8'))
    dup = []
    for i in range(1, len(rows)):
        if rows[i] != rows[i - 1]:
            continue
        a, z = (sm[i - 1], sm[i])
        key = lambda m: (m['file'], m['member'], m['record'])
        assert key(a) != key(z), (i, a, z)
        dup.append({'line': i + 1, 'text': rows[i], 'sources': [a, z]})
    assert all((re.fullmatch('[123]+', ''.join(re.findall('[\\x20-\\x7e]', a['text']))) for a in audit['ascii']))
    audit['adjacent_duplicates'] = dup
    (WORK / 'final_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    print('ADJACENT DUPLICATES', len(dup), 'all from distinct source records')
    print('ASCII', len(audit['ascii']), 'all source nameplate digits')
    print('DUPLICATE SAMPLE', dup[:3])

def rich():
    out = []
    for p in (ROOT / 'raw').glob('*.texts.json'):
        stem = p.name.split('.')[0]
        folder = ROOT / 'decompiled' / stem / 'chunks'
        if not folder.exists():
            continue
        keys = cjson(next(folder.glob('KEY_*')))['entries']
        meta = member_metadata(stem)
        parsed = set()
        for r in json.loads(p.read_text(encoding='utf-8')):
            if r['tag'] != 'XMED':
                continue
            parsed.add(r['index'])
            k = next((k for k in keys if k['fourCC'] == 'XMED' and k['sectionID'] == r['index']), None)
            name = meta[k['castID']]['name'] if k else ''
            v = {'file': stem, 'name': name, **r}
            out.append(v)
            print('RICH', stem, name, repr(r['text'][:400]))
        for k in keys:
            if k['fourCC'] == 'XMED' and k['sectionID'] not in parsed:
                print('RICH OTHER', stem, k, meta[k['castID']]['name'])
                out.append({'file': stem, 'name': meta[k['castID']]['name'], 'kind': 'not_decoded', 'chunk': k['sectionID']})
    (WORK / 'rich_audit.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print('RICH TOTAL', len(out))
if __name__ == '__main__':
    if '--rich' in sys.argv:
        rich()
    elif '--postcheck' in sys.argv:
        postcheck()
    elif '--macros' in sys.argv:
        macros()
    elif '--verify' in sys.argv:
        verify()
    elif '--refs' in sys.argv:
        references()
    elif '--score' in sys.argv:
        score_probe()
    elif '--other' in sys.argv:
        other()
    elif '--details' in sys.argv:
        details()
    else:
        probe()
