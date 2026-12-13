# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Render Japanese Samurai Love Ballad dialogue, choices, summaries and letters."""
from pathlib import Path
import argparse
import collections
import hashlib
import json
import re
NAME = re.compile('\\{G_(?:Given|Family)Nameja\\}')
PAIR = re.compile('\\{G_FamilyNameja\\}[ \\u3000]?\\{G_GivenNameja\\}')

def parameter(data, key):
    p = data.get(key, {})
    if not p.get('hasValue'):
        return ''
    text = p.get('dynamicValue', {}).get('ValueText') or p.get('value', '')
    assert isinstance(text, str)
    for expr in p.get('dynamicValue', {}).get('Expressions', []):
        assert NAME.fullmatch(expr), expr
    return text

def normalize(text, hero):
    text = PAIR.sub(hero, text)
    text = NAME.sub(hero, text)
    assert '{' not in text and '}' not in text
    return text.replace('\r\n', '').replace('\n', '').replace('\r', '')

def assemble(cache, native, hero):
    scripts = cache['scripts']
    jp = {n[:-2] for n in scripts if n.endswith('ja')}
    en = {n[:-2] for n in scripts if n.endswith('en')}
    assert jp == en and len(jp) == 97
    assert jp == {r[0] for r in native['StaticScriptJa']['strings']}
    assert jp == {r[0] for r in native['StaticChapterJa']['strings']}
    assert jp == {r[0] for r in native['StaticOpenInfo']['strings']}
    assert not cache['other_command_text']
    p = cache['tables']['Assets/NaninovelData/Resources/Naninovel/Configuration/TextPrintersConfiguration.asset']
    d = p['Metadata']['metas'][p['Metadata']['ids'].index('Dialogue')]
    display = {k: d[k] for k in ('AutoReset', 'AutoWait', 'AutoLineBreak', 'AuthoredTemplate')}
    assert display == {'AutoReset': 1, 'AutoWait': 1, 'AutoLineBreak': 0, 'AuthoredTemplate': ''}
    assert p['DefaultPrinterId'] == 'Dialogue'
    rows = []
    counts = collections.Counter()
    macros = collections.Counter()
    missing = []
    unquoted = []
    choicegroups = []

    def add(kind, text, author='', **source):
        macros.update(NAME.findall(text + author))
        value = normalize(text, hero)
        label = normalize(author.split('/', 1)[0], hero)
        if label and value[:1] not in ('「', '『', '（', '('):
            unquoted.append({'source': source, 'author': label, 'text': text})
            assert (source.get('script'), source.get('source_line'), text) == ('1180601ja', 200, '瞬きをしたほんの一瞬で、壁際に追い詰められる。')
        assert value.strip() and (not any((ord(c) < 32 for c in value)))
        rows.append({'output_line': len(rows) + 1, 'kind': kind, 'source_text': text, 'source_author': author, 'text': label + value, **source})
        counts[kind] += 1
    for name in sorted(scripts):
        if not name.endswith('ja'):
            continue
        script = scripts[name]
        events = script['events']
        labels = {e['data']['labelText'] for e in events if e['kind'] == 'LabelScriptLine'}
        assert len(labels) == sum((e['kind'] == 'LabelScriptLine' for e in events))
        assert script['display_refs'] == sum((e['kind'] in ('CMsg', 'AddChoice') for e in events))
        group = []
        for event in events:
            kind, data, line = (event['kind'], event['data'], event['line'])
            if kind in ('CMsg', 'AddChoice'):
                spot = data['playbackSpot']
                assert spot['scriptName'] == name and spot['lineIndex'] == line
                assert not data['ConditionalExpression']['hasValue']
                text = parameter(data, 'Text' if kind == 'CMsg' else 'ChoiceSummary')
                author = parameter(data, 'AuthorId') if kind == 'CMsg' else ''
                if kind == 'CMsg':
                    for k in ('PrinterId', 'ResetPrinter', 'DefaultPrinter', 'WaitForInput', 'LineBreaks', 'AuthorNameFurigana'):
                        assert not data[k]['hasValue'], (name, line, k)
                    assert data['RevealSpeed']['hasValue'] and data['RevealSpeed']['value'] == 1.0
                    counts['authored'] += bool(author)
                else:
                    target = data['GotoPath']['value']
                    assert not target['name']['hasValue'] and target['value']['value'] in labels
                    assert data['AutoPlay']['value'] == data['ShowHandler']['value'] == 1
                    group.append(line)
                if text.strip():
                    add(kind, text, author, script=name, source_line=line)
                else:
                    counts['empty_display'] += 1
            elif kind == 'Goto':
                target = data['Path']['value']
                external = target['name']['value'] if target['name']['hasValue'] else ''
                dest = target['value']['value'] if target['value']['hasValue'] else ''
                if external or dest not in labels:
                    missing.append((name, line, external, dest))
            elif kind == 'Stop':
                assert len(group) == 2, (name, group)
                choicegroups.append({'script': name, 'source_lines': group})
                group = []
        assert not group
    for i, (script, thumbnail, text) in enumerate(native['StaticChapterJa']['strings']):
        if text.strip():
            add('summary', text, script=script + 'ja', source_line=i)
    for i, (script, title, title_en, body, body_en) in enumerate(native['StaticLetter']['strings']):
        assert set(script.split('/')) <= jp, (i, script)
        assert title.strip() and body.strip()
        add('letter', '【' + title + '】' + body, script=script + 'ja', source_line=i)
    assert counts['CMsg'] == 26617 and counts['AddChoice'] == 254 and (counts['summary'] == 96) and (counts['letter'] == 103)
    assert len(rows) == 27070
    summary = {'rows': len(rows), 'japanese_scripts': len(jp), 'english_scripts': len(en), 'counts': dict(counts), 'display': display, 'multi_segment_pages': 0, 'choice_groups': len(choicegroups), 'macros': dict(macros), 'source_missing_targets': missing, 'unquoted_dialogue': unquoted, 'hero': hero, 'native_tables': {k: {'rows': len(v['strings']), 'schema': v['schema'], 'constructor': v['constructor']} for k, v in native.items()}}
    return (rows, summary)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cache', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--native', type=Path, help='Separate parsed constant tables, for an existing cache')
    p.add_argument('--hero', required=True, help='Authorized name for both protagonist slots')
    p.add_argument('--audit', type=Path)
    p.add_argument('--allow', type=Path, help='Write exact source-derived choice and letter-title exceptions')
    a = p.parse_args()
    cache = json.loads(a.cache.read_text(encoding='utf-8'))
    native = json.loads(a.native.read_text(encoding='utf-8')) if a.native else cache['native']
    rows, summary = assemble(cache, native, a.hero)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('w', encoding='utf-8-sig', newline='\n') as out:
        for r in rows:
            out.write(r['text'] + '\n')
    summary.update(output_bytes=a.output.stat().st_size, sha256=hashlib.sha256(a.output.read_bytes()).hexdigest())
    if a.allow:
        a.allow.parent.mkdir(parents=True, exist_ok=True)
        values = sorted({r['text'] for r in rows if r['kind'] in ('AddChoice', 'letter')})
        a.allow.write_text('#@sources: Exact AddChoice and Letter title/body records verified against typed and native tables.\n' + '\n'.join(values) + '\n', encoding='utf-8', newline='\n')
    if a.audit:
        a.audit.mkdir(parents=True, exist_ok=True)
        (a.audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (a.audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as out:
            for r in rows:
                out.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in ('unquoted_dialogue', 'native_tables')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
