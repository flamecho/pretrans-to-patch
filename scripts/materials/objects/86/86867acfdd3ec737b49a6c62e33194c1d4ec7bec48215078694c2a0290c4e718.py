# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Typed Voltage Naninovel scripts and the unindexed ChapterSummary asset."""
import collections
import hashlib
import re
import struct
from pathlib import Path
from .ukkari import Catalog, CONFIG_ROOT, NAME, commands, heroize, parameter
ID = re.compile('\\d{9}')
JP = re.compile('[ぁ-ヿ一-鿿]')
HEROES = ('桐沢', '花井', '天王寺', '野村', '氷室')
ROLE = {'1101': '花井', '1102': '天王寺', '1201': '花井', '1202': '天王寺', '1206': '桐沢', '1207': '野村', '1209': '氷室', '1307': '野村', '1309': '氷室', '1406': '桐沢', '1407': '野村', '1409': '氷室', '1501': '花井', '1502': '天王寺', '1506': '桐沢', '1507': '野村', '1509': '氷室', '1601': '花井', '1602': '天王寺', '1606': '桐沢', '1609': '氷室'}
COMMON = {'110000011', '150000301'}
TABLES = {CONFIG_ROOT + 'TextPrintersConfiguration.asset', CONFIG_ROOT + 'CustomVariablesConfiguration.asset', 'Assets/Static/BacklogCharaData.asset', 'Assets/Static/CharaIDs.asset'}

def romfs(source):
    source = Path(source)
    if (source / 'romfs/Data').is_dir():
        source = source / 'romfs'
    if not (source / 'Data').is_dir():
        raise ValueError('Expected the game directory or its RomFS')
    return source

def metadata(raw):
    if struct.unpack_from('<II', raw) != (4205910959, 29):
        raise ValueError('Expected IL2CPP metadata version 29')
    pairs = [struct.unpack_from('<II', raw, 8 + i * 8) for i in range(20)]
    for off, size in pairs:
        if off + size > len(raw):
            raise ValueError('Metadata section exceeds file')
    table, table_len = pairs[0]
    base, size = pairs[1]
    if table_len % 8:
        raise ValueError('Invalid metadata string literal table')
    literals = []
    for off in range(table, table + table_len, 8):
        length, index = struct.unpack_from('<II', raw, off)
        if index + length > size:
            raise ValueError('Literal exceeds data section')
        literals.append(raw[base + index:base + index + length].decode('utf-8'))
    string_base, string_len = pairs[2]
    field_base, field_len = pairs[11]
    type_base, type_len = pairs[19]
    if type_len % 88 or field_len % 12:
        raise ValueError('Unexpected v29 type or field layout')

    def string(index):
        if not 0 <= index < string_len:
            raise ValueError('Invalid metadata identifier')
        end = raw.index(b'\x00', string_base + index, string_base + string_len)
        return raw[string_base + index:end].decode('utf-8')
    summary_fields = None
    for off in range(type_base, type_base + type_len, 88):
        name = string(struct.unpack_from('<I', raw, off)[0])
        if name != 'StaticChapterSummary':
            continue
        start = struct.unpack_from('<i', raw, off + 32)[0]
        count = struct.unpack_from('<H', raw, off + 68)[0]
        if start < 0 or (start + count) * 12 > field_len or summary_fields is not None:
            raise ValueError('Invalid or duplicate StaticChapterSummary definition')
        summary_fields = [string(struct.unpack_from('<I', raw, field_base + i * 12)[0]) for i in range(start, start + count)]
    if summary_fields != ['summariesJa', 'summariesEn']:
        raise ValueError('Narrative summary fields differ from this build')
    return ({s for s in literals if ID.fullmatch(s)}, summary_fields)

def summary_arrays(source, field_order):
    import UnityPy
    from UnityPy.classes import PPtr
    path = source / 'Data/sharedassets0.assets'
    env = UnityPy.load(str(path))
    matches = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        base = obj.read_typetree(check_read=False)
        if base.get('m_Name') != 'ChapterSummary':
            continue
        script = PPtr(**base['m_Script'], assetsfile=obj.assets_file).read()
        if script.m_ClassName != 'StaticChapterSummary':
            raise ValueError('ChapterSummary has an unexpected component type')
        raw = obj.get_raw_data()
        name_length = struct.unpack_from('<I', raw, 28)[0]
        if raw[32:32 + name_length].decode('utf-8') != 'ChapterSummary':
            raise ValueError('Unexpected MonoBehaviour base fields')
        pos = 32 + name_length + 3 & ~3
        arrays = {}
        for field in field_order:
            if pos + 4 > len(raw):
                raise ValueError('Truncated narrative summary array')
            count = struct.unpack_from('<I', raw, pos)[0]
            pos += 4
            if count > 10000:
                raise ValueError('Unexpected narrative summary count')
            texts = []
            for _ in range(count):
                if pos + 4 > len(raw):
                    raise ValueError('Truncated summary string header')
                length = struct.unpack_from('<I', raw, pos)[0]
                pos += 4
                if pos + length > len(raw):
                    raise ValueError('Truncated narrative summary string')
                texts.append(raw[pos:pos + length].decode('utf-8'))
                pos = pos + length + 3 & ~3
            arrays[field] = texts
        if pos != len(raw):
            raise ValueError('Unconsumed narrative summary bytes')
        matches.append((obj.path_id, arrays))
    if len(matches) != 1:
        raise ValueError('Expected exactly one ChapterSummary in scene resources')
    return (matches[0], hashlib.sha256(path.read_bytes()).hexdigest())

def target(data, field):
    param = data[field]
    if not param['hasValue'] or param.get('dynamicValue', {}).get('Expressions'):
        raise ValueError('Unsupported dynamic jump target')
    value = param['value']
    return (value['name']['value'] if value['name']['hasValue'] else '', value['value']['value'] if value['value']['hasValue'] else '')

def extract(source, hero='主人公'):
    import UnityPy
    source = romfs(source)
    catalog = Catalog(source)
    ja = {p for p in catalog.ids if re.fullmatch('Assets/NaninovelData/Scripts/\\d{9}ja\\.nani', p)}
    en = {p for p in catalog.ids if re.fullmatch('Assets/NaninovelData/Scripts/\\d{9}en\\.nani', p)}
    debug = {p for p in catalog.ids if p == 'Assets/Debug/sandbox.nani'}
    all_scripts = {p for p in catalog.ids if p.endswith('.nani')}
    if all_scripts != ja | en | debug:
        raise ValueError('Unclassified Naninovel script paths')
    raw_meta = (source / 'Data/Managed/Metadata/global-metadata.dat').read_bytes()
    literal_ids, fields = metadata(raw_meta)
    ja_ids = {p.rsplit('/', 1)[-1][:-7] for p in ja}
    en_ids = {p.rsplit('/', 1)[-1][:-7] for p in en}
    if ja_ids != literal_ids or not en_ids <= ja_ids:
        raise ValueError('Packaged scripts and metadata story IDs differ')
    (summary_object, summaries), summary_hash = summary_arrays(source, fields)
    paths = ja | TABLES
    scripts, tables, sources = ({}, {}, [])
    versions = set()
    for bundle in catalog.bundles(paths):
        path = source / 'Data/StreamingAssets/aa/Switch' / bundle
        bundle_raw = path.read_bytes()
        sources.append({'bundle': bundle, 'bytes': len(bundle_raw), 'sha256': hashlib.sha256(bundle_raw).hexdigest()})
        if bundle_raw.startswith(b'UnityFS\x00'):
            versions.add(bundle_raw[12:].split(b'\x00', 2)[1].decode('ascii'))
        env = UnityPy.load(str(path))
        for file in env.files.values():
            if getattr(file, 'unity_version', ''):
                versions.add(file.unity_version)
        for asset_path, pointer in env.container.items():
            if asset_path not in paths:
                continue
            tree = pointer.read_typetree()
            if asset_path in ja:
                name = tree['m_Name']
                if asset_path.rsplit('/', 1)[-1] != name + '.nani' or name in scripts:
                    raise ValueError('Invalid or duplicate script object')
                events = list(commands(tree))
                visible = sum((kind in {'CMsg', 'AddChoice'} for _, kind, _ in events))
                all_visible = sum((r['type']['class'] in {'CMsg', 'AddChoice'} for r in tree['references']['RefIds']))
                if visible != all_visible:
                    raise ValueError('Unconsumed visible command references: ' + name)
                scripts[name] = events
            else:
                if asset_path in tables:
                    raise ValueError('Duplicate configuration asset')
                tables[asset_path] = tree
    if {n + '.nani' for n in scripts} != {p.rsplit('/', 1)[-1] for p in ja} or set(tables) != TABLES:
        raise ValueError('Catalog/object coverage differs')
    backlog = tables['Assets/Static/BacklogCharaData.asset']['charaDatas']
    if tuple((x['NamesJa'][0] for x in backlog)) != HEROES or tables['Assets/Static/CharaIDs.asset']['charaIDs'] != [1, 2, 3, 4, 5]:
        raise ValueError('Character registration belongs to a different edition')
    printer = tables[CONFIG_ROOT + 'TextPrintersConfiguration.asset']
    metas = printer['Metadata']
    dialogue = metas['metas'][metas['ids'].index('Dialogue')]
    config = {k: dialogue[k] for k in ('AutoReset', 'AutoWait', 'AutoLineBreak', 'AuthoredTemplate')}
    if printer['DefaultPrinterId'] != 'Dialogue' or config != {'AutoReset': 1, 'AutoWait': 1, 'AutoLineBreak': 0, 'AuthoredTemplate': ''}:
        raise ValueError('Unverified message display configuration')
    rows = []
    counts = collections.Counter()
    macros = collections.Counter()
    routes = collections.Counter()
    groups = collections.Counter()
    per_script = []
    for name, events in sorted(scripts.items()):
        sid = name[:-2]
        names = {parameter(d, 'AuthorId') for _, k, d in events if k == 'CMsg'}
        if sid in COMMON:
            role = '共通'
            if not names.intersection(HEROES):
                raise ValueError('Unverified common prologue: ' + sid)
        else:
            role = ROLE.get(sid[:4])
            if not role or role not in names:
                raise ValueError('Unverified title/route membership: ' + sid)
        routes[role] += 1
        first = len(rows) + 1
        group_index = 0
        choice_open = False
        labels = {d['labelText'] for _, k, d in events if k == 'LabelScriptLine'}
        for line, kind, data in events:
            counts[kind] += 1
            if kind in {'CMsg', 'AddChoice'}:
                if data['ConditionalExpression']['hasValue'] or data['playbackSpot']['scriptName'] != name or data['playbackSpot']['lineIndex'] != line:
                    raise ValueError('Unsupported display condition or playback source')
                text = parameter(data, 'Text' if kind == 'CMsg' else 'ChoiceSummary')
                author = parameter(data, 'AuthorId') if kind == 'CMsg' else ''
                if not text.strip():
                    raise ValueError('Empty visible command')
                macros.update(NAME.findall(text + author))
                if kind == 'CMsg':
                    for field in ('PrinterId', 'ResetPrinter', 'DefaultPrinter', 'WaitForInput', 'LineBreaks'):
                        if data[field]['hasValue']:
                            raise ValueError('Unverified message parameter override')
                    counts['authored_messages'] += bool(author)
                else:
                    external, label = target(data, 'GotoPath')
                    if external or label not in labels:
                        raise ValueError('Choice target is not a local label')
                    if not choice_open:
                        group_index += 1
                        choice_open = True
                    groups[name, group_index] += 1
                output = heroize(author, hero) + heroize(text, hero)
                if any((ord(c) < 32 for c in output)):
                    raise ValueError('Unresolved output control character')
                rows.append({'output_line': len(rows) + 1, 'script': name, 'source_line': line, 'kind': kind, 'text': output, 'source_text': text, 'source_author': author})
            elif kind == 'Goto':
                external, label = target(data, 'Path')
                if external or label not in labels:
                    raise ValueError('Jump target is not a local label')
            else:
                if kind == 'Stop':
                    choice_open = False
                for param in data.values():
                    if isinstance(param, dict) and param.get('hasValue') and isinstance(param.get('value'), str) and JP.search(param['value']):
                        raise ValueError('Unclassified Japanese command parameter: ' + kind)
        if choice_open:
            raise ValueError('Unclosed choice group: ' + sid)
        per_script.append({'script': name, 'role': role, 'first_line': first, 'rows': len(rows) - first + 1})
    for index, text in enumerate(summaries['summariesJa']):
        if not text.strip():
            raise ValueError('Empty narrative summary')
        output = heroize(text, hero)
        rows.append({'output_line': len(rows) + 1, 'script': 'ChapterSummary', 'source_line': index, 'kind': 'summary', 'text': output, 'source_text': text, 'source_author': ''})
    expected = counts['CMsg'] + counts['AddChoice'] + len(summaries['summariesJa'])
    if len(rows) != expected:
        raise ValueError('Source/output counts do not close')
    summary = {'japanese_scripts': len(ja), 'english_scripts': len(en), 'debug_scripts': sorted(debug), 'japanese_only_scripts': sorted(ja_ids - en_ids), 'metadata_story_ids': len(literal_ids), 'routes': dict(routes), 'commands': dict(counts), 'name_macros': dict(macros), 'choices': counts['AddChoice'], 'choice_groups': len(groups), 'choice_group_sizes': dict(collections.Counter(groups.values())), 'narrative_summaries': len(summaries['summariesJa']), 'english_summaries': len(summaries['summariesEn']), 'rows': len(rows), 'multi_segment_pages': 0, 'dialogue_config': config, 'unity_versions': sorted(versions), 'predefined_variables': tables[CONFIG_ROOT + 'CustomVariablesConfiguration.asset']['PredefinedVariables'], 'summary_object': summary_object, 'summary_source_sha256': summary_hash, 'metadata_sha256': hashlib.sha256(raw_meta).hexdigest(), 'catalog_sha256': hashlib.sha256(catalog.raw).hexdigest(), 'sources': sources, 'scripts': per_script}
    return (rows, summary)
