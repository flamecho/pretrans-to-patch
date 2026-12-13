"""Freeze source/current visible text and conservative donor candidates."""
from collections import Counter, defaultdict
import re
import sqlite3
import unicodedata
from project import *

def parse(path):
    lines = path.read_text('utf-8-sig').splitlines()
    records = []
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if re.match('\\s*@talk\\b', line):
            start = i
            body = []
            while i < len(lines) and (not lines[i].strip().startswith('@')):
                value = lines[i]
                i += 1
                if value.strip() and (not value.strip().startswith((';', '*'))):
                    body.append(value)
            if body:
                records.append({'kind': 'dialogue', 'command': line, 'line': start, 'lines': body, 'text': ''.join(body)})
        elif re.match('\\s*@choice\\b', line):
            m = re.search('\\btext=(.*?)(?=\\s+file=|;|$)', line)
            target = re.search('\\bfile=([^;\\r\\n]+)', line)
            assert m and target, (path, line)
            records.append({'kind': 'choice', 'command': line, 'line': i, 'lines': [m[1]], 'text': m[1], 'target': target[1].strip()})
    return records

def normalized(s):
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', s.replace('<pf>', '瑞希')))

def main():
    exact = defaultdict(list)
    norm = defaultdict(list)
    dbpath, = (WORK / 'database').glob('*.sqlite')
    with sqlite3.connect(dbpath.resolve().as_uri() + '?mode=ro', uri=True) as db:
        for ident, source, mt, origin in db.execute('select id,source,machineTrans,origin from artificialtrans'):
            tr = json.loads(mt or '{}').get('rengong')
            if not isinstance(tr, str) or not tr.strip():
                continue
            entry = {'row_id': ident, 'target': tr}
            for sourcekey in {source, origin} - {None, ''}:
                exact[sourcekey].append(entry)
                norm[normalized(sourcekey)].append(entry)
    records = []
    counts = Counter()
    unmatched = []
    diverged = []
    for path in sorted((WORK / 'original/script_text').glob('*.txt')):
        if path.name.startswith('test'):
            continue
        original = parse(path)
        current = parse(WORK / 'baseline/script_text' / path.name)
        assert len(original) == len(current), path
        for ordinal, (a, b) in enumerate(zip(original, current)):
            assert a['kind'] == b['kind']
            if a['kind'] == 'choice':
                assert a['target'] == b['target'], (path, a, b)
            matches = exact.get(a['text']) or norm.get(normalized(a['text'])) or []
            unique = sorted(set((e['target'] for e in matches)))
            method = 'exact' if a['text'] in exact else 'whitespace_default_name' if matches else 'none'
            row = {'script': path.stem, 'ordinal': ordinal, 'source': a, 'baseline': b, 'donor_match_method': method, 'donor_candidates': matches, 'body_macro_counts': [a['text'].count('<pf>'), b['text'].count('<pf>')]}
            records.append(row)
            counts[a['kind']] += 1
            counts['match_' + method] += 1
            if len(unique) != 1:
                unmatched.append(row)
            elif normalized(unique[0]) != normalized(b['text']):
                diverged.append(row)
    raw = load(WORK / 'typed_resources.json')
    ui = []
    for a, b in zip(raw['original']['font_consumers'], raw['baseline']['font_consumers']):
        assert (a['file'], a['id']) == (b['file'], b['id'])
        ui.append({'file': a['file'], 'id': a['id'], 'gameobject': a.get('gameobject'), 'source': a['tree']['m_Text'], 'baseline': b['tree']['m_Text']})
    chars = set(''.join((r['baseline']['text'] for r in records)))
    chars.update(''.join((r['baseline'] for r in ui)))
    for tb in raw['baseline']['tables']:

        def allstrings(v):
            if isinstance(v, str):
                yield v
            elif isinstance(v, dict):
                for x in v.values():
                    yield from allstrings(x)
            elif isinstance(v, list):
                for x in v:
                    yield from allstrings(x)
        chars.update(''.join(allstrings(tb['tree'])))
    (WORK / 'required_preflight_characters.txt').write_text(''.join(sorted(chars)), encoding='utf-8')
    save(WORK / 'text_inventory.json', records)
    save(WORK / 'translation_match_review.json', {'unmatched_or_ambiguous': unmatched, 'different_from_donor': diverged})
    save(WORK / 'ui_text_inventory.json', ui)
    summary = {'counts': dict(counts), 'scripts': len(list((WORK / 'original/script_text').glob('*.txt'))), 'unmatched_or_ambiguous': len(unmatched), 'baseline_differs_from_single_donor': len(diverged), 'preflight_characters': len(chars), 'ui_font_consumers': len(ui), 'donor_provenance': 'DeepSeek-V4.1-Flash machine translation, unreviewed, per supplied archive notice', 'stage': 'inventory only; candidates require contextual review; existing wording not modified', 'runtime_tested': False}
    save(REPORT / '文本与译库初检.json', summary)
    progress(f"初检提取{counts['dialogue']:,}条对白、{counts['choice']}条选项；保存原文/现有译文/译库候选对照，未修改正文。")
if __name__ == '__main__':
    main()
