# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Typed Japanese Masquerade Kiss dialogue, choices, name macros and summaries."""

class _PretransRequiredProfile:
    """Lazy caller-owned literal/JSON profile; no file access during import."""

    def __init__(self, variable):
        self.variable = variable
        self.value = None

    def _load(self):
        if self.value is None:
            import os, json, ast
            path = os.environ.get(self.variable)
            if not path:
                raise ValueError('Provide caller-owned profile path in ' + self.variable)
            with open(path, 'r', encoding='utf-8') as handle:
                text = handle.read()
            self.value = json.loads(text) if path.lower().endswith('.json') else ast.literal_eval(text)
        return self.value

    def __getitem__(self, key):
        return self._load()[key]

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return len(self._load())

    def __contains__(self, key):
        return key in self._load()

    def get(self, *args):
        return self._load().get(*args)

    def items(self):
        return self._load().items()

    def keys(self):
        return self._load().keys()

    def values(self):
        return self._load().values()
import collections
import hashlib
import re
from pathlib import Path
from .ukkari import Catalog, CONFIG_ROOT, NAME, commands, heroize, parameter
from .tokuso import metadata, romfs, summary_arrays, target
SCRIPT = re.compile('Assets/NaninovelData/Scripts/(\\d{9})(ja|en)\\.nani')
TABLES = {CONFIG_ROOT + 'TextPrintersConfiguration.asset', CONFIG_ROOT + 'CustomVariablesConfiguration.asset', 'Assets/Static/BacklogCharaData.asset', 'Assets/Static/CharaIDs.asset', 'Assets/Static/ScriptJa.asset', 'Assets/Static/ScriptEn.asset', 'Assets/Static/OpenInfo.asset', 'Assets/Static/StoryList.asset'}
CHARACTERS = (('獅堂', '和臣', 'シドウ', 'カズオミ', '獅堂和臣'), ('司波', '譲', 'シバ', 'ユズル', '司波譲'), ('添島', '啓', 'ソエジマ', 'ケイ', '添島啓'), ('ボス',))
ROLES = {'1': '獅堂和臣', '2': '司波譲', '3': '添島啓', '4': 'ボス'}
ABSENT = _PretransRequiredProfile('PRETRANS_PROFILE_EA9EBCF7391E')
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
    raw_meta = (source / 'Data/Managed/Metadata/global-metadata.dat').read_bytes()
    literal_ids, fields = metadata(raw_meta)
    if len(ja) != 421 or {SCRIPT.fullmatch(p)[1] for p in ja} != literal_ids or {SCRIPT.fullmatch(p)[1] for p in en} != literal_ids:
        raise ValueError('Masquerade Kiss edition story coverage differs')
    (summary_id, summaries), summary_hash = summary_arrays(source, fields)
    scripts, tables, sources, versions = ({}, {}, [], set())
    paths = ja | TABLES
    for bundle in catalog.bundles(paths):
        path = source / 'Data/StreamingAssets/aa/Switch' / bundle
        raw = path.read_bytes()
        sources.append({'bundle': bundle, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        env = UnityPy.load(str(path))
        for asset in env.assets:
            versions.add(str(asset.unity_version))
        for resource, obj in env.container.items():
            if resource not in paths:
                if resource.endswith('ja.nani'):
                    raise ValueError('Unindexed Japanese script in selected bundle')
                continue
            tree = obj.read_typetree()
            if resource in ja:
                if resource in scripts or resource.rsplit('/', 1)[-1] != tree['m_Name'] + '.nani':
                    raise ValueError('Duplicate or mismatched Script')
                events = list(commands(tree))
                refs = [(r['rid'], r['type']['class']) for r in tree['references']['RefIds']]
                if sum((k in {'CMsg', 'AddChoice'} for _, k in refs)) != sum((k in {'CMsg', 'AddChoice'} for _, k, _ in events)):
                    raise ValueError('Unconsumed display command reference')
                scripts[resource] = {'name': tree['m_Name'], 'events': events, 'refs': refs}
            else:
                if resource in tables:
                    raise ValueError('Duplicate configuration')
                tables[resource] = tree
    if set(scripts) != ja or set(tables) != TABLES:
        raise ValueError('Catalog and typed object coverage differ')
    return {'scripts': scripts, 'tables': tables, 'summaries': summaries, 'summary_object': summary_id, 'summary_hash': summary_hash, 'sources': sources, 'unity_versions': sorted(versions), 'catalog_sha256': hashlib.sha256(catalog.raw).hexdigest(), 'metadata_sha256': hashlib.sha256(raw_meta).hexdigest(), 'debug_scripts': sorted(debug), 'english_scripts': len(en)}

def assemble(cache, hero):
    if not hero.strip() or any((ord(c) < 32 or c in '{}\ufeff' for c in hero)):
        raise ValueError('Invalid protagonist placeholder')
    tables = cache['tables']
    chars = tables['Assets/Static/BacklogCharaData.asset']['charaDatas']
    if tuple((tuple(c['NamesJa']) for c in chars)) != CHARACTERS or tables['Assets/Static/CharaIDs.asset']['charaIDs'] != [1, 2, 3, 4]:
        raise ValueError('Character registration belongs to a different title')
    printers = tables[CONFIG_ROOT + 'TextPrintersConfiguration.asset']
    metas = printers['Metadata']
    dialogue = metas['metas'][metas['ids'].index('Dialogue')]
    config = {k: dialogue[k] for k in ('AutoReset', 'AutoWait', 'AutoLineBreak', 'AuthoredTemplate')}
    if printers['DefaultPrinterId'] != 'Dialogue' or config != {'AutoReset': 1, 'AutoWait': 1, 'AutoLineBreak': 0, 'AuthoredTemplate': ''}:
        raise ValueError('Unverified dialogue layout')
    if tables[CONFIG_ROOT + 'CustomVariablesConfiguration.asset']['PredefinedVariables']:
        raise ValueError('Protagonist defaults changed')
    rows, per_script = ([], [])
    counts, macros, routes, groups = (collections.Counter() for _ in range(4))
    for path, script in sorted(cache['scripts'].items()):
        name, events = (script['name'], script['events'])
        sid = name[:-2]
        names = {parameter(d, 'AuthorId') for _, k, d in events if k == 'CMsg'}
        bodies = [parameter(d, 'Text') for _, k, d in events if k == 'CMsg']
        if sid == '100000011':
            role = '共通序章'
            if names != {''} or len(bodies) != 10 or bodies[-1] != '今夜のターゲットは？':
                raise ValueError('Unverified common opening')
        else:
            role = ROLES.get(sid[3])
            if not role or (role not in names and ABSENT.get(sid) not in bodies):
                raise ValueError('Unverified route membership: ' + sid)
        routes[role] += 1
        labels = {d['labelText'] for _, k, d in events if k == 'LabelScriptLine'}
        if len(labels) != sum((k == 'LabelScriptLine' for _, k, _ in events)):
            raise ValueError('Duplicate local label')
        if sum((k in {'CMsg', 'AddChoice'} for _, k in script['refs'])) != sum((k in {'CMsg', 'AddChoice'} for _, k, _ in events)):
            raise ValueError('Unconsumed display references')
        first = len(rows) + 1
        group, choice_open = (0, False)
        for line, kind, data in events:
            counts[kind] += 1
            if kind in {'CMsg', 'AddChoice'}:
                spot = data['playbackSpot']
                if data['ConditionalExpression']['hasValue'] or spot['scriptName'] != name or spot['lineIndex'] != line:
                    raise ValueError('Unverified display condition/source')
                text = parameter(data, 'Text' if kind == 'CMsg' else 'ChoiceSummary')
                author = parameter(data, 'AuthorId') if kind == 'CMsg' else ''
                if not text.strip():
                    raise ValueError('Blank display payload')
                macros.update(NAME.findall(author + text))
                if kind == 'CMsg':
                    for field in ('PrinterId', 'ResetPrinter', 'DefaultPrinter', 'WaitForInput', 'LineBreaks'):
                        if data[field]['hasValue']:
                            raise ValueError('Unverified message override: ' + field)
                    counts['named_text'] += bool(author)
                else:
                    external, label = target(data, 'GotoPath')
                    if external or label not in labels:
                        raise ValueError('Unresolved choice target')
                    if not choice_open:
                        group += 1
                        choice_open = True
                    groups[name, group] += 1
                value = heroize(author, hero) + heroize(text, hero)
                if any((ord(c) < 32 for c in value)):
                    raise ValueError('Unresolved control character')
                counts['body_lf'] += text.count('\n')
                counts['text_rows' if kind == 'CMsg' else 'choice_rows'] += 1
                rows.append({'output_line': len(rows) + 1, 'script': name, 'source_line': line, 'kind': kind, 'text': value, 'source_text': text, 'source_author': author})
            elif kind == 'Goto':
                external, label = target(data, 'Path')
                if external or label not in labels:
                    raise ValueError('Unresolved local jump')
            elif kind == 'Stop':
                choice_open = False
            elif kind not in {'LabelScriptLine', 'EmptyScriptLine', 'CommentScriptLine'}:
                for p in data.values():
                    if isinstance(p, dict) and p.get('hasValue'):
                        value = p.get('dynamicValue', {}).get('ValueText') or p.get('value', '')
                        if isinstance(value, str) and JP.search(value):
                            raise ValueError('Unclassified Japanese command field: ' + kind)
        if choice_open:
            raise ValueError('Unclosed choice group')
        per_script.append({'name': name, 'role': role, 'first_line': first, 'rows': len(rows) - first + 1})
    summaries = cache['summaries']['summariesJa']
    if len(summaries) != 42:
        raise ValueError('Unexpected narrative summary count')
    for i, text in enumerate(summaries):
        if not text.strip():
            raise ValueError('Blank narrative summary')
        rows.append({'output_line': len(rows) + 1, 'script': 'ChapterSummary', 'source_line': i, 'kind': 'summary', 'text': heroize(text, hero), 'source_text': text, 'source_author': ''})
    if len(rows) != counts['text_rows'] + counts['choice_rows'] + len(summaries):
        raise ValueError('Source/output counts do not close')
    summary = {'japanese_scripts': len(cache['scripts']), 'english_scripts': cache.get('english_scripts', 421), 'rows': len(rows), 'counts': dict(counts), 'routes': dict(routes), 'name_macros': dict(macros), 'choice_groups': len(groups), 'choice_group_sizes': dict(collections.Counter(groups.values())), 'narrative_summaries': len(summaries), 'multi_segment_pages': 0, 'dialogue_config': config, 'summary_object': cache['summary_object'], 'summary_source_sha256': cache['summary_hash'], 'scripts': per_script}
    for key in ('unity_versions', 'catalog_sha256', 'metadata_sha256', 'sources', 'debug_scripts'):
        if key in cache:
            summary[key] = cache[key]
    return (rows, summary)
