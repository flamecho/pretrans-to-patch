# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Typed Romance MD (Switch 1.0.2) scripts, names, choices and narrative summaries."""
from pathlib import Path
import collections, hashlib, json, re
from _lib.ukkari import Catalog, CONFIG_ROOT, NAME, commands, heroize, parameter
from _lib.tokuso import metadata, romfs, summary_arrays, target
SCRIPT = re.compile('Assets/NaninovelData/Scripts/(\\d{9,10})(ja|en)\\.nani')
CHARACTERS = (('高堂宗近', '宗近', 'タカドウ', 'ムネチカ'), ('宝生哲也', '哲也', 'ホウショウ', 'テツヤ'), ('江國楓', '楓', 'エゾノ', 'カエデ'), ('京極千太郎', '千太郎', 'キョウゴク', 'センタロウ'), ('霞俊希', '俊希', 'カスミ', 'トシキ'), ('松永栄一', '栄一', 'マツナガ', 'エイイチ'))
TABLES = {CONFIG_ROOT + 'TextPrintersConfiguration.asset', CONFIG_ROOT + 'CustomVariablesConfiguration.asset', 'Assets/Static/BacklogCharaData.asset', 'Assets/Static/CharaIDs.asset'}
JP = re.compile('[ぁ-ヿ一-鿿]')

def load(source):
    import UnityPy
    source = romfs(source)
    catalog = Catalog(source)
    paths = set()
    en = set()
    debug = set()
    for path in catalog.ids:
        if not path.endswith('.nani'):
            continue
        match = SCRIPT.fullmatch(path)
        if match:
            (paths if match[2] == 'ja' else en).add(path)
        elif path == 'Assets/Debug/sandbox.nani':
            debug.add(path)
        else:
            raise ValueError('Unclassified script ' + path)
    raw_meta = (source / 'Data/Managed/Metadata/global-metadata.dat').read_bytes()
    ids, fields = metadata(raw_meta)
    if len(paths) != 447 or len(en) != 447 or {SCRIPT.fullmatch(p)[1] for p in paths} != ids | {'1506010561'} or ({SCRIPT.fullmatch(p)[1] for p in en} != ids | {'1506010561'}):
        raise ValueError('Verified Romance MD edition registration changed')
    scripts = {}
    tables = {}
    sources = []
    counts = collections.Counter()
    for bundle in catalog.bundles(paths | TABLES):
        file = source / 'Data/StreamingAssets/aa/Switch' / bundle
        sources.append({'bundle': bundle, 'bytes': file.stat().st_size, 'sha256': hashlib.sha256(file.read_bytes()).hexdigest()})
        env = UnityPy.load(str(file))
        for path, obj in env.container.items():
            if path not in paths | TABLES:
                continue
            tree = obj.read_typetree()
            if path in TABLES:
                if path in tables:
                    raise ValueError('Duplicate table')
                tables[path] = tree
                continue
            if path in scripts or path.rsplit('/', 1)[-1] != tree['m_Name'] + '.nani':
                raise ValueError('Duplicate or mismatched Script')
            events = []
            names = set()
            visible = sum((r['type']['class'] in {'CMsg', 'AddChoice'} for r in tree['references']['RefIds']))
            for line, kind, data in commands(tree):
                counts[kind] += 1
                if kind in ('CMsg', 'AddChoice'):
                    spot = data['playbackSpot']
                    if spot['scriptName'] != tree['m_Name'] or spot['lineIndex'] != line:
                        raise ValueError('Playback source mismatch')
                    txt = parameter(data, 'Text' if kind == 'CMsg' else 'ChoiceSummary')
                    author = parameter(data, 'AuthorId') if kind == 'CMsg' else ''
                    names.add(author)
                    flags = {k: v for k, v in data.items() if isinstance(v, dict) and v.get('hasValue') and (k not in ('Text', 'AuthorId', 'ChoiceSummary', 'GotoPath'))}
                    events.append({'line': line, 'kind': kind, 'text': txt, 'author': author, 'flags': flags, 'target': target(data, 'GotoPath') if kind == 'AddChoice' else None})
                elif kind in ('Goto', 'Stop', 'CEnd', 'LabelScriptLine', 'CommentScriptLine'):
                    events.append({'line': line, 'kind': kind, 'data': data})
                else:
                    for value in data.values():
                        if isinstance(value, dict) and value.get('hasValue'):
                            text = value.get('dynamicValue', {}).get('ValueText') or value.get('value', '')
                            if isinstance(text, str) and JP.search(text):
                                raise ValueError('Unclassified command text ' + kind)
            if visible != sum((e['kind'] in ('CMsg', 'AddChoice') for e in events)):
                raise ValueError('Unconsumed display references')
            scripts[path] = {'name': tree['m_Name'], 'events': events, 'visible_refs': visible, 'names': sorted(names)}
    if set(scripts) != paths or set(tables) != TABLES:
        raise ValueError('Resource coverage mismatch')
    (summary_id, summaries), summary_hash = summary_arrays(source, fields)
    return {'scripts': scripts, 'tables': tables, 'summaries': summaries, 'summary_object': summary_id, 'summary_sha256': summary_hash, 'sources': sources, 'catalog_sha256': hashlib.sha256(catalog.raw).hexdigest(), 'metadata_sha256': hashlib.sha256(raw_meta).hexdigest(), 'english_scripts': len(en), 'debug_scripts': sorted(debug), 'source_command_counts': dict(counts)}

def assemble(cache, hero='主人公'):
    if not hero.strip() or any((ord(c) < 32 or c in '{}\ufeff' for c in hero)):
        raise ValueError('Invalid protagonist value')
    tables = cache['tables']
    chars = tuple((tuple(c['NamesJa']) for c in tables['Assets/Static/BacklogCharaData.asset']['charaDatas']))
    if chars != CHARACTERS or tables['Assets/Static/CharaIDs.asset']['charaIDs'] != [1, 2, 3, 4, 5, 6]:
        raise ValueError('Character registry belongs to another title')
    aliases = set((x for c in CHARACTERS for x in c))
    printers = tables[CONFIG_ROOT + 'TextPrintersConfiguration.asset']
    m = printers['Metadata']
    dialogue = m['metas'][m['ids'].index('Dialogue')]
    config = {k: dialogue[k] for k in ('AutoReset', 'AutoWait', 'AutoLineBreak', 'AuthoredTemplate')}
    if printers['DefaultPrinterId'] != 'Dialogue' or config != {'AutoReset': 1, 'AutoWait': 1, 'AutoLineBreak': 0, 'AuthoredTemplate': ''}:
        raise ValueError('Display configuration changed')
    if tables[CONFIG_ROOT + 'CustomVariablesConfiguration.asset']['PredefinedVariables']:
        raise ValueError('Name initialization changed')
    rows = []
    counts = collections.Counter()
    macros = collections.Counter()
    choice_groups = []
    per_script = []
    missing_labels = []
    for path, script in sorted(cache['scripts'].items()):
        if not SCRIPT.fullmatch(path) or not script['name'].endswith('ja'):
            raise ValueError('Non-Japanese script')
        if not set(script['names']).intersection(aliases):
            raise ValueError('Unverified title ownership ' + path)
        events = script['events']
        labels = {e['data']['labelText'] for e in events if e['kind'] == 'LabelScriptLine'}
        if len(labels) != sum((e['kind'] == 'LabelScriptLine' for e in events)):
            raise ValueError('Duplicate labels')
        if script['visible_refs'] != sum((e['kind'] in ('CMsg', 'AddChoice') for e in events)):
            raise ValueError('Visible reference mismatch')
        start = len(rows) + 1
        group = []
        last = -1
        for event in events:
            kind = event['kind']
            line = event['line']
            if line <= last:
                raise ValueError('Source order mismatch')
            last = line
            if kind in ('CMsg', 'AddChoice'):
                text, author, flags = (event['text'], event['author'], event['flags'])
                if not text.strip():
                    raise ValueError('Empty visible text')
                if kind == 'CMsg':
                    if set(flags) != {'RevealSpeed'} or flags['RevealSpeed']['value'] != 1.0:
                        raise ValueError('Unverified message override')
                    counts['authored_messages'] += bool(author)
                    if not JP.search(text):
                        counts['symbol_or_ascii_messages'] += 1
                else:
                    if set(flags) != {'OnSelected', 'AutoPlay', 'ShowHandler'} or flags['AutoPlay']['value'] != 1 or flags['ShowHandler']['value'] != 1:
                        raise ValueError('Unverified choice display override')
                    external, label = event['target']
                    if external or label not in labels:
                        raise ValueError('Unresolved choice target')
                    group.append((line, label, text))
                macros.update(NAME.findall(text + author))
                displayed = heroize(text, hero)
                if author and text[:1] not in '「『（':
                    if (script['name'], line, author, text) != ('130301061ja', 1112, '江國楓', '──そうなの？\u3000どうして？'):
                        raise ValueError('Unverified authored text without speech punctuation')
                    displayed = '「' + displayed + '」'
                    counts['unquoted_dialogue_wrapped'] += 1
                value = heroize(author, hero) + displayed
                if any((ord(c) < 32 for c in value)):
                    raise ValueError('Control character after rendering')
                rows.append({'output_line': len(rows) + 1, 'script': script['name'], 'source_line': line, 'kind': kind, 'text': value, 'source_text': text, 'source_author': author})
                counts[kind] += 1
            elif kind == 'Goto':
                external, label = target(event['data'], 'Path')
                if external or label not in labels:
                    if (script['name'], line, external, label) != ('110200271ja', 109, '', '110200270_1'):
                        raise ValueError('Unresolved jump target ' + script['name'] + ':' + str(line) + ' ' + repr((external, label)))
                    missing_labels.append({'script': script['name'], 'source_line': line, 'target': label})
            elif kind == 'Stop':
                if len(group) != 2:
                    raise ValueError('Unverified choice group size')
                choice_groups.append({'script': script['name'], 'choices': group})
                group = []
        if group:
            raise ValueError('Unclosed choice group')
        if sum((e['kind'] == 'CEnd' for e in events)) != 1:
            raise ValueError('Script termination changed')
        per_script.append({'script': script['name'], 'first_line': start, 'rows': len(rows) + 1 - start})
    summaries = cache['summaries']['summariesJa']
    if len(summaries) != 48 or len(cache['summaries']['summariesEn']) != 48:
        raise ValueError('Narrative summary coverage changed')
    for index, text in enumerate(summaries):
        if not text.strip():
            raise ValueError('Empty narrative summary')
        rows.append({'output_line': len(rows) + 1, 'script': 'ChapterSummary', 'source_line': index, 'kind': 'summary', 'text': heroize(text, hero), 'source_text': text, 'source_author': ''})
    if counts['CMsg'] != 101814 or counts['AddChoice'] != 674 or len(rows) != 102536:
        raise ValueError('Source/output closure changed')
    summary = {k: v for k, v in cache.items() if k not in ('scripts', 'tables', 'summaries', 'summary')}
    summary.update(japanese_scripts=len(cache['scripts']), rows=len(rows), counts=dict(counts), narrative_summaries=len(summaries), choice_groups=len(choice_groups), name_macros=dict(macros), dialogue_config=config, multi_segment_pages=0, authored_messages=counts['authored_messages'], narration_messages=counts['CMsg'] - counts['authored_messages'], scripts=per_script, foreign_scripts_excluded=0, source_missing_labels=missing_labels)
    return (rows, summary)
