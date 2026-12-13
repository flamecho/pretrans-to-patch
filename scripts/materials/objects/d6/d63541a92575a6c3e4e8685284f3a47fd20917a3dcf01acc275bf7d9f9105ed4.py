# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Typed Naninovel resources for 最後の恋、僕にください (Switch).

Use indexed Script lines and managed references. Confirm this edition by
the character table, metadata story IDs, precise author aliases and source
text for the one chapter where its route character has no authored line.
"""
import collections
import hashlib
import re
from pathlib import Path
from .ukkari import Catalog, CONFIG_ROOT, NAME, commands, heroize, parameter
from .tokuso import metadata, romfs, summary_arrays, target
SCRIPT = re.compile('Assets/NaninovelData/Scripts/(\\d{9})(ja|en)\\.nani')
TABLES = {CONFIG_ROOT + 'TextPrintersConfiguration.asset', CONFIG_ROOT + 'CustomVariablesConfiguration.asset', 'Assets/Static/BacklogCharaData.asset', 'Assets/Static/CharaIDs.asset', 'Assets/Static/ChapterSummary.asset'}
CHARACTERS = (('藤島', '彰', 'フジシマ', 'アキ'), ('桃井', '柊一朗', 'シュウイチロウ', 'モモイ'), ('菊池', '颯介', 'ソウスケ', 'キクチ'), ('芹澤', '和輝', 'カズキ', 'セリザワ'), ('立花', '夏向', 'カナタ', 'タチバナ'))
ALIASES = {'アキ': {'アキ', '藤島', '彰'}, '桃井': {'桃井', '柊一朗'}, '颯介': {'颯介', '菊池'}, '和輝': {'和輝', '芹澤'}, 'カナタ': {'カナタ', '立花', '夏向'}}
ROLES = {'1': 'アキ', '2': '桃井', '4': '颯介', '6': '和輝', '7': 'カナタ'}
COMMON = {'110000001', '210000001'}
EMPTY = ('220101031ja', 315)
JP = re.compile('[ぁ-ヿ一-鿿]')

def load(source):
    import UnityPy
    source = romfs(source)
    catalog = Catalog(source)
    ja, en, debug = (set(), set(), set())
    for path in catalog.ids:
        if not path.endswith('.nani'):
            continue
        match = SCRIPT.fullmatch(path)
        if match:
            (ja if match[2] == 'ja' else en).add(path)
        elif path == 'Assets/Debug/sandbox.nani':
            debug.add(path)
        else:
            raise ValueError('Unclassified script path: ' + path)
    ja_ids = {SCRIPT.fullmatch(p)[1] for p in ja}
    en_ids = {SCRIPT.fullmatch(p)[1] for p in en}
    raw_meta = (source / 'Data/Managed/Metadata/global-metadata.dat').read_bytes()
    literal_ids, fields = metadata(raw_meta)
    if ja_ids != literal_ids or en_ids != ja_ids:
        raise ValueError('Edition story IDs, Japanese and English resources differ')
    (summary_id, summaries), summary_hash = summary_arrays(source, fields)
    paths = ja | TABLES
    scripts, tables, sources = ({}, {}, [])
    versions = set()
    for bundle in catalog.bundles(paths):
        file = source / 'Data/StreamingAssets/aa/Switch' / bundle
        raw = file.read_bytes()
        sources.append({'bundle': bundle, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        env = UnityPy.load(str(file))
        for asset in env.assets:
            versions.add(str(asset.unity_version))
        for path, obj in env.container.items():
            if path not in paths:
                continue
            tree = obj.read_typetree()
            if path in ja:
                name = tree['m_Name']
                if path.rsplit('/', 1)[-1] != name + '.nani' or path in scripts:
                    raise ValueError('Invalid or duplicate Script object')
                events = list(commands(tree))
                visible = sum((r['type']['class'] in {'CMsg', 'AddChoice'} for r in tree['references']['RefIds']))
                if visible != sum((k in {'CMsg', 'AddChoice'} for _, k, _ in events)):
                    raise ValueError('Unconsumed visible managed references: ' + name)
                scripts[path] = {'name': name, 'events': events, 'visible_refs': visible}
            else:
                if path in tables:
                    raise ValueError('Duplicate configuration asset')
                tables[path] = tree
    if set(scripts) != ja or set(tables) != TABLES:
        raise ValueError('Catalog and object coverage differ')
    return {'scripts': scripts, 'tables': tables, 'sources': sources, 'versions': sorted(versions), 'summaries': summaries, 'summary_id': summary_id, 'summary_hash': summary_hash, 'english_scripts': len(en), 'debug_scripts': sorted(debug), 'catalog_hash': hashlib.sha256(catalog.raw).hexdigest(), 'metadata_hash': hashlib.sha256(raw_meta).hexdigest(), 'metadata_ids': literal_ids}

def assemble(cache, hero):
    if not hero.strip() or any((ord(c) < 32 or c in '{}\ufeff' for c in hero)):
        raise ValueError('Invalid protagonist placeholder')
    tables = cache['tables']
    registered = tuple((tuple(d['NamesJa']) for d in tables['Assets/Static/BacklogCharaData.asset']['charaDatas']))
    if registered != CHARACTERS or tables['Assets/Static/CharaIDs.asset']['charaIDs'] != [1, 2, 3, 4, 5]:
        raise ValueError('Character table belongs to another game or edition')
    printers = tables[CONFIG_ROOT + 'TextPrintersConfiguration.asset']
    metas = printers['Metadata']
    dialogue = metas['metas'][metas['ids'].index('Dialogue')]
    config = {k: dialogue[k] for k in ('AutoReset', 'AutoWait', 'AutoLineBreak', 'AuthoredTemplate')}
    if printers['DefaultPrinterId'] != 'Dialogue' or config != {'AutoReset': 1, 'AutoWait': 1, 'AutoLineBreak': 0, 'AuthoredTemplate': ''}:
        raise ValueError('Unverified message display configuration')
    if tables[CONFIG_ROOT + 'CustomVariablesConfiguration.asset']['PredefinedVariables']:
        raise ValueError('Name initialization changed; recheck the authorized policy')
    for lang in ('Ja', 'En'):
        if tables['Assets/Static/ChapterSummary.asset']['summaries' + lang] != cache['summaries']['summaries' + lang]:
            raise ValueError('Catalog and scene narrative summaries differ')
    rows = []
    counts = collections.Counter()
    macros = collections.Counter()
    routes = collections.Counter()
    groups = collections.Counter()
    per_script = []
    empty_records = []
    aliases = set().union(*ALIASES.values())
    for path, script in sorted(cache['scripts'].items()):
        name = script['name']
        sid = name[:-2]
        events = script['events']
        if not name.endswith('ja'):
            raise ValueError('Non-Japanese script in assembly')
        names = {parameter(d, 'AuthorId') for _, k, d in events if k == 'CMsg'}
        if not names.intersection(aliases):
            raise ValueError('Script has no verified title character: ' + name)
        if sid in COMMON:
            role = '共通'
        elif sid.startswith('9201'):
            role = '特典'
        else:
            role = ROLES.get(sid[3])
            if not role:
                raise ValueError('Unclassified route: ' + sid)
            if not names.intersection(ALIASES[role]):
                first_text = next((parameter(d, 'Text') for _, k, d in events if k == 'CMsg'))
                if sid != '210601061' or first_text != '「親に挨拶したい」と言ってくれた和輝。':
                    raise ValueError('Unverified route character: ' + sid)
        routes[role] += 1
        labels = {d['labelText'] for _, k, d in events if k == 'LabelScriptLine'}
        if len(labels) != sum((k == 'LabelScriptLine' for _, k, _ in events)):
            raise ValueError('Duplicate local label')
        first = len(rows) + 1
        group = 0
        choice_open = False
        for line, kind, data in events:
            counts[kind] += 1
            if kind in {'CMsg', 'AddChoice'}:
                spot = data['playbackSpot']
                if data['ConditionalExpression']['hasValue'] or spot['scriptName'] != name or spot['lineIndex'] != line:
                    raise ValueError('Unverified display condition or source')
                text = parameter(data, 'Text' if kind == 'CMsg' else 'ChoiceSummary')
                author = parameter(data, 'AuthorId') if kind == 'CMsg' else ''
                macros.update(NAME.findall(text + author))
                if kind == 'CMsg':
                    for field in ('PrinterId', 'ResetPrinter', 'DefaultPrinter', 'WaitForInput', 'LineBreaks'):
                        if data[field]['hasValue']:
                            raise ValueError('Unverified message override: ' + field)
                    if not text:
                        if (name, line) != EMPTY or data['Text']['hasValue'] or author != '{G_GivenNameja}':
                            raise ValueError('Unverified empty message: ' + name)
                        empty_records.append({'script': name, 'source_line': line, 'author': author})
                        continue
                    counts['authored_messages'] += bool(author)
                else:
                    external, label = target(data, 'GotoPath')
                    if external or label not in labels:
                        raise ValueError('Choice target is not a local label')
                    if not choice_open:
                        group += 1
                        choice_open = True
                    groups[name, group] += 1
                if not text.strip():
                    raise ValueError('Unverified blank visible text')
                value = heroize(author, hero) + heroize(text, hero)
                if any((ord(c) < 32 for c in value)):
                    raise ValueError('Unresolved control character')
                counts['text_rows' if kind == 'CMsg' else 'choice_rows'] += 1
                rows.append({'output_line': len(rows) + 1, 'script': name, 'source_line': line, 'kind': kind, 'text': value, 'source_text': text, 'source_author': author})
            elif kind == 'Goto':
                external, label = target(data, 'Path')
                if external or label not in labels:
                    raise ValueError('Jump target is not a local label')
            elif kind == 'Stop':
                choice_open = False
            elif kind not in {'LabelScriptLine', 'EmptyScriptLine', 'CommentScriptLine'}:
                for param in data.values():
                    if not isinstance(param, dict) or not param.get('hasValue'):
                        continue
                    value = param.get('dynamicValue', {}).get('ValueText') or param.get('value', '')
                    if isinstance(value, str) and JP.search(value):
                        raise ValueError('Unclassified Japanese command parameter: ' + kind)
        if choice_open:
            raise ValueError('Unclosed choice group')
        per_script.append({'name': name, 'role': role, 'first_line': first, 'rows': len(rows) - first + 1})
    summaries = cache['summaries']['summariesJa']
    for i, text in enumerate(summaries):
        if not text.strip():
            raise ValueError('Empty narrative summary')
        rows.append({'output_line': len(rows) + 1, 'script': 'ChapterSummary', 'source_line': i, 'kind': 'summary', 'text': heroize(text, hero), 'source_text': text, 'source_author': ''})
    if len(rows) != counts['text_rows'] + counts['choice_rows'] + len(summaries):
        raise ValueError('Source/output counts do not close')
    summary = {'japanese_scripts': len(cache['scripts']), 'english_scripts': cache['english_scripts'], 'rows': len(rows), 'counts': dict(counts), 'routes': dict(routes), 'name_macros': dict(macros), 'choice_groups': len(groups), 'choice_group_sizes': dict(collections.Counter(groups.values())), 'narrative_summaries': len(summaries), 'english_summaries': len(cache['summaries']['summariesEn']), 'empty_records': empty_records, 'multi_segment_pages': 0, 'dialogue_config': config, 'unity_versions': cache['versions'], 'catalog_sha256': cache['catalog_hash'], 'metadata_sha256': cache['metadata_hash'], 'summary_source_sha256': cache['summary_hash'], 'summary_object': cache['summary_id'], 'sources': cache['sources'], 'scripts': per_script}
    return (rows, summary)

def extract(source, hero):
    return assemble(load(source), hero)
