# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Read the typed Naninovel scripts and narrative summaries in Ukkarikon's RomFS."""
from pathlib import Path
import base64
import collections
import hashlib
import json
import re
import struct
SCRIPT_PATH = re.compile('(\\d+)(ja|en)\\.nani$')
PAIR = re.compile('\\{G_FamilyNameja\\}[ \\u3000]?\\{G_GivenNameja\\}')
NAME = re.compile('\\{G_(?:Family|Given)Nameja\\}')
CONFIG_ROOT = 'Assets/NaninovelData/Resources/Naninovel/Configuration/'
TABLE_PATHS = {'Assets/Static/ChapterSummary.asset', CONFIG_ROOT + 'TextPrintersConfiguration.asset', CONFIG_ROOT + 'CustomVariablesConfiguration.asset'}

def heroize(text, hero='主人公'):
    text = PAIR.sub(hero, text)
    text = NAME.sub(hero, text)
    if '{' in text or '}' in text:
        raise ValueError('Unrecognized dynamic text: ' + text)
    return text.replace('\r\n', '').replace('\n', '').replace('\r', '')

def parameter(data, name):
    p = data.get(name, {})
    if not p.get('hasValue'):
        return ''
    dynamic = p.get('dynamicValue', {})
    text = dynamic.get('ValueText') or p.get('value', '')
    if not isinstance(text, str):
        raise ValueError('Expected a string parameter: ' + name)
    for expression in dynamic.get('Expressions', []):
        if not NAME.fullmatch(expression):
            raise ValueError('Unrecognized expression: ' + expression)
    return text

class Catalog:

    def __init__(self, root):
        self.root = root
        self.path = root / 'Data/StreamingAssets/aa/catalog.json'
        self.raw = self.path.read_bytes()
        data = json.loads(self.raw.decode('utf-8'))
        self.ids = data['m_InternalIds']
        raw = base64.b64decode(data['m_EntryDataString'])
        count = struct.unpack_from('<i', raw)[0]
        assert len(raw) == 4 + count * 28
        self.entries = [struct.unpack_from('<7i', raw, 4 + i * 28) for i in range(count)]
        raw = base64.b64decode(data['m_BucketDataString'])
        self.buckets = []
        off = 4
        for _ in range(struct.unpack_from('<i', raw)[0]):
            _, count = struct.unpack_from('<2i', raw, off)
            off += 8
            self.buckets.append(struct.unpack_from('<' + 'i' * count, raw, off))
            off += count * 4
        assert off == len(raw)

    def bundles(self, paths):
        seen, result = (set(), set())

        def visit(i):
            if i in seen:
                return
            seen.add(i)
            row = self.entries[i]
            path = self.ids[row[0]]
            if path.endswith('.bundle'):
                result.add(path.rsplit('/', 1)[-1])
            if row[2] >= 0:
                for child in self.buckets[row[2]]:
                    visit(child)
        found = set()
        for i, row in enumerate(self.entries):
            path = self.ids[row[0]]
            if path in paths:
                found.add(path)
                visit(i)
        if found != set(paths):
            raise ValueError('Catalog paths missing: ' + repr(set(paths) - found))
        return sorted(result)

def commands(tree):
    refs = {r['rid']: r for r in tree['references']['RefIds']}
    assert len(refs) == len(tree['references']['RefIds'])
    last = -1
    for entry in tree['lines']:
        row = refs[entry['rid']]
        cls, data = (row['type']['class'], row['data'])
        line = data['lineIndex']
        assert line > last
        last = line
        if cls == 'CommandScriptLine':
            command = refs[data['command']['rid']]
            yield (line, command['type']['class'], command['data'])
        elif cls == 'GenericTextScriptLine':
            for rid in data['inlinedCommands']:
                command = refs[rid['rid']]
                yield (line, command['type']['class'], command['data'])
        elif cls in ('EmptyScriptLine', 'LabelScriptLine', 'CommentScriptLine'):
            yield (line, cls, data)
        else:
            raise ValueError('Unknown script line class: ' + cls)

def extract(root, hero='主人公'):
    import UnityPy
    root = Path(root)
    if not (root / 'Data').is_dir() and (root / 'romfs/Data').is_dir():
        root = root / 'romfs'
    catalog = Catalog(root)
    jp, en, debug = (set(), set(), set())
    for path in catalog.ids:
        if not path.endswith('.nani'):
            continue
        match = SCRIPT_PATH.fullmatch(path.rsplit('/', 1)[-1])
        if match:
            (jp if match[2] == 'ja' else en).add(path)
        elif path == 'Assets/Debug/sandbox.nani':
            debug.add(path)
        else:
            raise ValueError('Unclassified script: ' + path)
    paths = jp | TABLE_PATHS
    tables, scripts, sources = ({}, {}, [])
    versions = set()
    for bundle in catalog.bundles(paths):
        source = root / 'Data/StreamingAssets/aa/Switch' / bundle
        raw = source.read_bytes()
        sources.append({'path': str(source), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        env = UnityPy.load(str(source))
        for file in env.files.values():
            if getattr(file, 'unity_version', ''):
                versions.add(file.unity_version)
        for path, obj in env.container.items():
            if path not in paths:
                continue
            tree = obj.read_typetree()
            if path in jp:
                name = tree['m_Name']
                assert path.rsplit('/', 1)[-1] == name + '.nani'
                assert name not in scripts
                scripts[name] = (path, list(commands(tree)))
            else:
                assert path not in tables
                tables[path] = tree
    assert {s[0] for s in scripts.values()} == jp
    assert set(tables) == TABLE_PATHS
    printers = tables[CONFIG_ROOT + 'TextPrintersConfiguration.asset']
    metadata = printers['Metadata']
    dialogue = metadata['metas'][metadata['ids'].index('Dialogue')]
    assert printers['DefaultPrinterId'] == 'Dialogue'
    assert dialogue['AutoReset'] == dialogue['AutoWait'] == 1
    assert dialogue['AutoLineBreak'] == 0
    assert dialogue['AuthoredTemplate'] == ''
    rows = []
    kinds = collections.Counter()
    macros = collections.Counter()
    groups = collections.Counter()
    authored = 0
    source_anomalies = []
    for name, (path, events) in sorted(scripts.items()):
        labels = {d['labelText'] for _, k, d in events if k == 'LabelScriptLine'}
        for line, kind, data in events:
            kinds[kind] += 1
            if kind not in ('CMsg', 'AddChoice'):
                continue
            assert not data.get('ConditionalExpression', {}).get('hasValue')
            text = parameter(data, 'Text' if kind == 'CMsg' else 'ChoiceSummary')
            author = parameter(data, 'AuthorId') if kind == 'CMsg' else ''
            if not text.strip():
                raise ValueError('Empty visible text in ' + name + ':' + str(line))
            for macro in NAME.findall(text + author):
                macros[macro] += 1
            if kind == 'CMsg':
                for field in ('PrinterId', 'ResetPrinter', 'DefaultPrinter', 'WaitForInput', 'LineBreaks'):
                    assert not data[field]['hasValue'], (name, line, field)
                authored += bool(author)
            else:
                target = data['GotoPath']['value']['value']['value']
                assert target in labels, (name, line, target)
                groups[name, target.rsplit('_', 1)[0]] += 1
            value = heroize(text, hero)
            label = heroize(author, hero)
            if label:
                value = label + value
            if '[99]' in text or (author and text[:1] not in '「『（'):
                source_anomalies.append({'script': name, 'line': line, 'author': author, 'text': text})
            rows.append({'output_line': len(rows) + 1, 'script': name, 'source_line': line, 'kind': kind, 'text': value, 'author': label, 'source_text': text, 'source_author': author})
    summaries = tables['Assets/Static/ChapterSummary.asset']['summariesJa']
    for index, text in enumerate(summaries):
        assert text.strip()
        rows.append({'output_line': len(rows) + 1, 'script': 'ChapterSummary', 'source_line': index, 'kind': 'summary', 'text': heroize(text, hero), 'author': '', 'source_text': text, 'source_author': ''})
    summary = {'japanese_scripts': len(jp), 'english_scripts': len(en), 'debug_scripts': sorted(debug), 'commands': dict(kinds), 'authored_messages': authored, 'narration_messages': kinds['CMsg'] - authored, 'choices': kinds['AddChoice'], 'choice_groups': len(groups), 'choice_group_sizes': dict(collections.Counter(groups.values())), 'narrative_summaries': len(summaries), 'rows': len(rows), 'multi_segment_pages': 0, 'name_macros': dict(macros), 'source_anomalies': source_anomalies, 'unity_versions': sorted(versions), 'sources': sources, 'catalog_sha256': hashlib.sha256(catalog.raw).hexdigest(), 'predefined_name_variables': tables[CONFIG_ROOT + 'CustomVariablesConfiguration.asset']['PredefinedVariables']}
    return (rows, summary)
