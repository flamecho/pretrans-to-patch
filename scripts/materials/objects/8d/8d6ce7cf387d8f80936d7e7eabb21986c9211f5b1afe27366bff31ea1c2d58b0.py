# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Build Crown Utage text from the structurally decoded book and chapter."""
import argparse, collections, json, re
from pathlib import Path
FIXED = {'PlayerName': 'レハト', 'ME': '僕', 'PlayerName_1': 'レ', 'PlayerName_2': 'ハ', 'PlayerName_3': 'ト'}
OPTIONAL_NEXT = {('Chara11', 8155), ('Chara11', 8167), ('Chara11', 8182)}
BATTLE_IDS = list(range(12)) + [14, 15, 17, 18]

def clean(text):

    def tag(m):
        s = m.group(0)
        if s.startswith('<param='):
            key = s[7:-1]
            return FIXED.get(key, s)
        if re.fullmatch('</?(?:ruby|color|speed|size|font)(?:=[^>]*)?>|<br\\s*/?>', s):
            return ''
        raise ValueError('Unrecognized text tag: ' + s)
    return re.sub('<[^>]*>', tag, text).replace('\r', '').replace('\n', '')

def wrap(name, text):
    if not name:
        return text
    return name + text if text.startswith(('「', '『', '（')) else name + '「' + text + '」'

def table(grid):
    header = grid['rows'][0]['strings']
    result = {}
    for row in grid['rows'][3:]:
        if row['isEmpty'] or row['isCommentOut']:
            continue
        d = dict(zip(header, row['strings']))
        key = d['Name']
        assert key not in result, key
        result[key] = d
    return result

def build(source):
    source = Path(source)
    book = json.loads((source / 'object_796.json').read_text(encoding='utf-8'))
    chapter = json.loads((source / 'object_795.json').read_text(encoding='utf-8'))
    scenarios = json.loads((source / 'object_797.json').read_text(encoding='utf-8'))
    assert book['m_Name'] == 'Crown.book' and book['importVersion'] == 0
    assert chapter['dataList'] == [{'m_FileID': 0, 'm_PathID': 796}]
    assert scenarios['chapters'] == [{'m_FileID': 0, 'm_PathID': 795}]
    assert len(book['importGridList']) == 26 and len(chapter['settingList']) == 44
    settings = {g['name'].split(':')[-1]: g for g in chapter['settingList']}
    params = {r['strings'][0]: r['strings'][2] if len(r['strings']) > 2 else '' for r in settings['Param']['rows'][1:] if r['strings']}
    for key, value in FIXED.items():
        assert params[key] == value, (key, params[key])
    choices = table(settings['SelectTbl{}'])
    endroll = table(settings['EndrollTbl{}'])
    dic = table(settings['Dic2Tbl{}'])
    bio = table(settings['DicTbl{}'])
    battle = table(settings['BattlemsgTbl{}'])
    lines = []
    origins = []
    counts = collections.Counter()
    used_choices = set()
    body_sources = set()
    body_consumed = set()
    special = []

    def emit(text, kind, sources):
        assert text and '\n' not in text and ('\r' not in text)
        lines.append(text)
        origins.append({'line': len(lines), 'kind': kind, 'sources': sources, 'text': text})
        counts[kind] += 1
    for grid in book['importGridList']:
        sheet = grid['name'].split(':')[-1]
        header = grid['rows'][grid['headerRow']]['strings']
        entities = dict(zip(grid['entityIndexTbl'], [v['originalStrings'] for v in grid['entityDataList']]))
        assert len(entities) == len(grid['entityDataList'])
        pending = []

        def flush(reason):
            nonlocal pending
            if not pending:
                return
            segments = []
            parts = []
            partname = None
            partsrc = []
            for item in pending:
                text = clean(item['text'])
                name = item['name']
                if partname is None:
                    partname = name
                if name != partname and parts:
                    parts = [wrap(partname, ''.join(parts))]
                    partname = ''
                    parts.append(wrap(name, text))
                else:
                    parts.append(text)
                partsrc.append(item['source'])
                if item['pc'] in ['Input', 'InputBr', 'InputBrPage', '']:
                    segments.append((wrap(partname, ''.join(parts)), partsrc))
                    parts = []
                    partname = None
                    partsrc = []
            if parts:
                segments.append((wrap(partname, ''.join(parts)), partsrc))
            start = len(lines) + 1
            for text, srcs in segments:
                emit(text, 'body', srcs)
                body_consumed.update(srcs)
            if len(segments) > 1:
                emit(''.join((s[0] for s in segments)), 'merged', [s for _, ss in segments for s in ss])
                counts['multi_pages'] += 1
            if len(pending) > 1:
                counts['combined_source_records'] += len(pending) - 1
                special.append({'sheet': sheet, 'sources': [v['source'] for v in pending], 'line': start, 'reason': reason})
            if (sheet, pending[0]['row']) in OPTIONAL_NEXT:
                assert len(pending) == 2 and len(segments) == 1
                last = pending[-1]
                emit(wrap(last['name'], clean(last['text'])), 'body_variant', [last['source']])
            pending = []
        for row in grid['rows'][grid['headerRow'] + 1:]:
            counts['source_records'] += 1
            if row['isEmpty'] or row['isCommentOut']:
                counts['empty_or_comment'] += 1
                continue
            d = dict(zip(header, entities.get(row['rowIndex'], row['strings'])))
            cmd = d.get('Command', '')
            rid = f"{sheet}:{row['rowIndex']}"
            if not cmd and d.get('Text', ''):
                body_sources.add(rid)
                counts['body_records'] += 1
                pc = d.get('PageCtrl', '')
                assert pc in ['', 'Input', 'InputBrPage', 'Br', 'Next'], (rid, pc)
                pending.append({'row': row['rowIndex'], 'source': rid, 'text': d['Text'], 'name': d.get('Arg1', ''), 'pc': pc})
                if pc in ['', 'InputBrPage']:
                    flush('text_page_end')
                continue
            if cmd.startswith('*') or cmd in ['EndPage', 'EndScenario', 'EXSelect', 'TimedSelection', 'SendMessage']:
                flush(cmd)
            if cmd in ['EXSelect', 'TimedSelection']:
                counts['selection_calls'] += 1
                prefix = '_'.join((d.get('Arg' + str(i), '') for i in [2, 3, 4]))
                number = 1
                while True:
                    key = f'{prefix}_{number}'
                    option = choices.get(key)
                    if not option or not option.get('text', ''):
                        break
                    used_choices.add(key)
                    text = option['text']
                    emit(text if text.startswith('●') else clean(text), 'choice', [rid, 'SelectTbl:' + key])
                    number += 1
                assert number > 1, ('Missing choices', rid, prefix)
            elif cmd == 'SendMessage':
                assert d.get('Arg1') == 'OpenInputDialog2'
                emit(clean(d['Text']), 'input_question', [rid])
            elif cmd == 'BattleSet':
                counts['battle_calls'] += 1
                for key in BATTLE_IDS:
                    emit(clean(battle[str(key)]['text']), 'battle', [rid, 'BattlemsgTbl:' + str(key)])
            elif cmd == 'EndrollSet':
                counts['endroll_calls'] += 1
                for i in range(11):
                    for j in range(21):
                        key = f'{i}_{j}'
                        entry = endroll.get(key)
                        if entry and entry.get('flag', '') and entry.get('text', ''):
                            emit(clean(entry['text']), 'epilogue', [rid, 'EndrollTbl:' + key])
            else:
                counts['nontext_records'] += 1
        flush('sheet_end')
    for i in range(12):
        keys = [str(i * 6 + j) for j in range(6)] if i < 11 else ['66']
        parts = [bio[k].get('text', '') for k in keys]
        title = re.sub('\\d+$', '', bio[keys[0]]['name'])
        emit('【' + title + '】' + clean(''.join(parts)), 'character_lore', ['DicTbl:' + k for k in keys if bio[k].get('text', '')])
    for key, entry in dic.items():
        emit('【' + entry['name'] + '】' + clean(entry['text']), 'dictionary', ['Dic2Tbl:' + key])
    assert body_sources == body_consumed
    counts['unique_choices'] = len(used_choices)
    counts['excluded_choice_rows'] = len(choices) - len(used_choices)
    counts['source_sheets'] = 26
    counts['setting_sheets'] = 44
    counts['body_source_coverage'] = len(body_consumed)
    counts['total_lines'] = len(lines)
    assert len(lines) == sum((counts[k] for k in ['body', 'body_variant', 'merged', 'choice', 'input_question', 'battle', 'epilogue', 'character_lore', 'dictionary']))
    return (lines, origins, dict(counts), special, sorted(set(choices) - used_choices))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source')
    ap.add_argument('output')
    ap.add_argument('--audit-dir', required=True)
    args = ap.parse_args()
    lines, origins, counts, special, excluded = build(args.source)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    audit = Path(args.audit_dir)
    audit.mkdir(parents=True, exist_ok=True)
    with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
        for row in origins:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    (audit / 'summary.json').write_text(json.dumps({'counts': counts, 'special_pages': special, 'excluded_choice_keys': excluded}, ensure_ascii=False, indent=2), encoding='utf-8')
    allow = output.parent.parent / '解析报告' / 'allow'
    allow.mkdir(parents=True, exist_ok=True)
    exceptions = list(dict.fromkeys((l for l in lines if '<param=' in l or l.startswith('●') or re.match('^&[A-Za-z_]\\w*', l))))
    (allow / (output.stem + '.allow')).write_text('#@runtime-templates: 用户选择保留源码运行时 <param=…>、&名札变量与 ●表引用；精确原文行来自源映射。\n' + '\n'.join(exceptions) + '\n', encoding='utf-8')
    print(json.dumps(counts, ensure_ascii=False))
    print('template exception lines', len(exceptions))
    print('special pages', len(special))
