# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Astoria typed Naninovel scripts, source scope and displayed English summaries."""
import collections, hashlib, json, re, struct
from pathlib import Path
from .astoria_native import native, MAIN_HASH, META_HASH
from .astoria_tenoke import dependencies
from .ukkari import commands, CONFIG_ROOT
DISPLAY = {'CMsg', 'PrintText', 'AddChoice'}
RETAIN = DISPLAY | {'Goto', 'Stop', 'CEnd', 'LabelScriptLine', 'CommentScriptLine', 'SetCustomVariable'}
NAME = re.compile('\\{G_(?:Given|Family)Nameen\\}')
PAIR = re.compile('\\{G_GivenNameen\\}[ \\u3000]*\\{G_FamilyNameen\\}|\\{G_FamilyNameen\\}[ \\u3000]*\\{G_GivenNameen\\}')
PROMPT = re.compile('<Make\\s+a\\s+(?:selection|choice)\\.?>')
LITERAL_NAMES = {'[USER_LAST NAME]', '[USER_FIRST_NAME'}
LITERAL_SOURCES = {('astoria_cerberus_s3_ep8', 169): '"Suit yourself, [USER_LAST NAME]."', ('astoria_cyprin_s2_ep6', 1224): '(Be patient, [USER_FIRST_NAME.)'}

def compact(data):
    out = {}
    for k, v in data.items():
        if isinstance(v, dict) and 'hasValue' in v:
            out[k] = {'hasValue': 0}
            if v['hasValue']:
                out[k] = {'hasValue': 1, 'value': v['value']}
                d = v.get('dynamicValue', {})
                if d.get('ValueText') or d.get('Expressions'):
                    out[k]['dynamicValue'] = {f: d[f] for f in ('ValueText', 'Expressions')}
        else:
            out[k] = v
    return out

def parameter(data, field):
    p = data.get(field, {})
    if not p.get('hasValue'):
        return ''
    d = p.get('dynamicValue', {})
    value = d.get('ValueText') or p.get('value', '')
    if not isinstance(value, str):
        raise ValueError('Non-string display parameter')
    for expression in d.get('Expressions', []):
        if not NAME.fullmatch(expression):
            raise ValueError('Unrecognized dynamic expression')
    return value

def normalized(value, hero):
    value = PAIR.sub(lambda _: hero, value)
    value = NAME.sub(lambda _: hero, value)
    for placeholder in LITERAL_NAMES:
        value = value.replace(placeholder, hero)
    if '{' in value or '}' in value:
        raise ValueError('Unresolved text macro')
    value = value.replace('<i>', '').replace('</i>', '')

    def wrap(match):
        before = value[match.start() - 1:match.start()] if match.start() else ''
        after = value[match.end():match.end() + 1]
        return ' ' if before and after and (not before.isspace()) and (not after.isspace()) else ''
    value = re.sub('[\\r\\n]+', wrap, value)
    if re.search('<[^>]+>', value):
        raise ValueError('Unclassified text tag')
    if any((ord(ch) < 32 or 57344 <= ord(ch) <= 63743 or ch == '�' for ch in value)):
        raise ValueError('Invalid output character')
    return value

def summaries(root):
    import UnityPy
    data = root / 'astoriafateskiss_Data'
    gm = UnityPy.load(str(data / 'globalgamemanagers.assets'))
    scripts = {o.path_id: o.read_typetree()['m_ClassName'] for o in gm.objects if o.type.name == 'MonoScript'}
    values = []
    for path in sorted(data.glob('sharedassets*.assets')):
        env = UnityPy.load(str(path))
        local = {o.path_id: o.read_typetree()['m_ClassName'] for o in env.objects if o.type.name == 'MonoScript'}
        for o in env.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            raw = o.get_raw_data()
            fid, pid = struct.unpack_from('<iq', raw, 16)
            if (local if fid == 0 else scripts).get(pid) != 'StaticChapterSummary':
                continue
            length = struct.unpack_from('<I', raw, 28)[0]
            off = 32 + length + 3 & ~3
            arrays = []
            for _ in range(2):
                count = struct.unpack_from('<I', raw, off)[0]
                off += 4
                strings = []
                for _ in range(count):
                    size = struct.unpack_from('<I', raw, off)[0]
                    off += 4
                    if off + size > len(raw):
                        raise ValueError('Summary string range')
                    strings.append(raw[off:off + size].decode('utf-8'))
                    off = off + size + 3 & ~3
                arrays.append(strings)
            if off != len(raw):
                raise ValueError('Incomplete summary object consumption')
            values.append({'file': path.name, 'id': o.path_id, 'ja': arrays[0], 'en': arrays[1]})
    if len(values) != 1 or len(values[0]['ja']) != 48 or len(values[0]['en']) != 67:
        raise ValueError('Displayed summary profile changed')
    return values

def source_hashes(root):
    data = root / 'astoriafateskiss_Data'
    _, bundles = dependencies(data / 'StreamingAssets/aa/catalog.json')
    files = [root / 'GameAssembly.dll', data / 'il2cpp_data/Metadata/global-metadata.dat', data / 'StreamingAssets/aa/catalog.json']
    files += sorted(data.glob('*.assets')) + sorted(data.glob('level*'))
    files += [data / 'StreamingAssets/aa/StandaloneWindows64' / b for b in sorted(bundles)]
    return [{'path': p.relative_to(root).as_posix(), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]

def load(root):
    import UnityPy
    root = Path(root)
    data = root / 'astoriafateskiss_Data'
    nt = native(root)
    paths, bundles = dependencies(data / 'StreamingAssets/aa/catalog.json')
    scripts = {}
    tables = {}
    counts = collections.Counter()
    other = collections.Counter()
    versions = set()
    wanted = {p for p in paths if p.endswith('.nani') or '/Static/' in p or '/Configuration/' in p}
    for index, bundle in enumerate(sorted(bundles)):
        source = data / 'StreamingAssets/aa/StandaloneWindows64' / bundle
        raw = source.read_bytes()
        if raw[:8] != b'UnityFS\x00':
            raise ValueError('Unexpected bundle signature')
        versions.add(raw[12:].split(b'\x00', 2)[1].decode('ascii'))
        env = UnityPy.load(raw)
        for path, obj in env.container.items():
            if path not in wanted:
                continue
            tree = obj.read_typetree()
            if path.endswith('.nani'):
                name = tree['m_Name']
                events = []
                rc = collections.Counter((r['type']['class'] for r in tree['references']['RefIds']))
                if path.rsplit('/', 1)[-1] != name + '.nani' or name in scripts:
                    raise ValueError('Script identity mismatch')
                for line, kind, d in commands(tree):
                    counts[kind] += 1
                    if kind in RETAIN:
                        events.append({'line': line, 'kind': kind, 'data': compact(d)})
                    else:
                        other[kind] += 1
                for k in DISPLAY:
                    if rc[k] != sum((e['kind'] == k for e in events)):
                        raise ValueError('Unconsumed display reference')
                scripts[name] = {'path': path, 'events': events, 'ref_counts': dict(rc)}
            else:
                if path in tables:
                    raise ValueError('Duplicate indexed configuration')
                tables[path] = tree
        if (index + 1) % 10 == 0:
            print('Read bundles', index + 1, flush=True)
    if {r['path'] for r in scripts.values()} | set(tables) != wanted:
        raise ValueError('Indexed text resource coverage mismatch')
    return {'scripts': scripts, 'tables': tables, 'native': nt, 'summaries': summaries(root), 'source_counts': dict(counts), 'other_counts': dict(other), 'versions': sorted(versions), 'verified_sources': source_hashes(root), 'profile': 1}

def scope(cache):
    scripts = cache['scripts']
    nt = cache['native']
    ordered = [r[0] for r in nt['StaticScript']['rows']]
    ids = set(ordered)
    if len(ids) != 461 or ids - set(scripts):
        raise ValueError('Registered script coverage mismatch')
    if {r[0] for r in nt['StaticOpenInfo']['rows']} != ids:
        raise ValueError('Continuation registration mismatch')
    if len(scripts) != 512 or 'sand_box' not in scripts:
        raise ValueError('Unexpected script inventory')
    extra = set(scripts) - ids - {'sand_box'}
    branches = {r[1] for r in nt['StaticBranchList']['rows']}
    if len(branches) != 24 or not branches <= extra:
        raise ValueError('Branch registration mismatch')
    for name in branches:
        if any((e['kind'] in DISPLAY for e in scripts[name]['events'])):
            raise ValueError('Branch has unclassified visible text')

    def message(name, nonempty=False, plain=False):
        result = []
        for e in scripts[name]['events']:
            if e['kind'] not in DISPLAY:
                continue
            if e['kind'] == 'AddChoice':
                raise ValueError('Duplicate ending unexpectedly has choices')
            d = e['data']
            if nonempty and (not parameter(d, 'Text').strip()):
                continue
            if plain:
                result.append((parameter(d, 'AuthorId'), parameter(d, 'Text')))
            else:
                result.append((e['kind'], d.get('Text'), d.get('AuthorId')))
        return result
    typo1 = 'astoria_chmera_s3_ep13_thrilling'
    good1 = 'astoria_chimera_s3_ep13_thrilling'
    typo2 = 'astoria_chimera_s2-pov-thirilling_ep1'
    good2 = 'astoria_chimera_s2-pov-thrilling_ep1'
    if message(typo1) != message(good1) or message(typo2, True, True) != message(good2, True, True):
        raise ValueError('Typo copy differs from registered script')
    merged = extra - branches - {typo1, typo2}
    if len(merged) != 24:
        raise ValueError('Unexpected unregistered story')
    for name in merged:
        a = name + '_thrilling'
        b = name + '_passionate'
        if a not in ids or b not in ids or message(name) != message(a) + message(b):
            raise ValueError('Unregistered ending contains unique text')
    return (ordered, {'control_branches': 24, 'merged_ending_copies': 24, 'typo_copies': 2, 'debug_scripts': 1})

def assemble(cache, hero):
    if not hero.strip() or any((ord(c) < 32 or c in '{}' for c in hero)):
        raise ValueError('Invalid name replacement')
    ordered, excluded = scope(cache)
    tables = cache['tables']
    nt = cache['native']
    printers = tables[CONFIG_ROOT + 'TextPrintersConfiguration.asset']
    meta = printers['Metadata']
    dialogue = meta['metas'][meta['ids'].index('Dialogue')]
    config = {k: dialogue[k] for k in ('AutoReset', 'AutoWait', 'AutoLineBreak', 'AuthoredTemplate')}
    if printers['DefaultPrinterId'] != 'Dialogue' or config != {'AutoReset': 1, 'AutoWait': 1, 'AutoLineBreak': 0, 'AuthoredTemplate': ''}:
        raise ValueError('Display configuration changed')
    if tables[CONFIG_ROOT + 'CustomVariablesConfiguration.asset']['PredefinedVariables']:
        raise ValueError('Source variable defaults changed')
    counts = collections.Counter()
    macros = collections.Counter()
    groups = collections.Counter()
    rows = []
    anomalies = []
    excluded_prompts = []
    empty = []
    volumes = collections.Counter()
    for name in ordered:
        events = cache['scripts'][name]['events']
        labels = {e['data']['labelText'] for e in events if e['kind'] == 'LabelScriptLine'}
        if len(labels) != sum((e['kind'] == 'LabelScriptLine' for e in events)):
            raise ValueError('Duplicate label')
        opened = False
        group = 0
        for e in events:
            line, kind, d = (e['line'], e['kind'], e['data'])
            if kind in DISPLAY:
                counts['source_' + kind] += 1
                spot = d['playbackSpot']
                if spot['scriptName'] != name or spot['lineIndex'] != line or d.get('ConditionalExpression', {}).get('hasValue'):
                    raise ValueError('Display source or condition changed')
                text = parameter(d, 'ChoiceSummary' if kind == 'AddChoice' else 'Text')
                author = parameter(d, 'AuthorId') if kind != 'AddChoice' else ''
                if not text.strip():
                    empty.append((name, line, kind))
                    counts['empty_' + kind] += 1
                    continue
                if kind == 'CMsg':
                    for f in ('PrinterId', 'ResetPrinter', 'DefaultPrinter', 'WaitForInput', 'LineBreaks'):
                        if d.get(f, {}).get('hasValue'):
                            raise ValueError('Unverified display override')
                    if PROMPT.fullmatch(text):
                        if author:
                            raise ValueError('Selection prompt unexpectedly authored')
                        excluded_prompts.append((name, line, text))
                        counts['ui_prompts'] += 1
                        continue
                    counts['messages'] += 1
                    counts['authored_messages'] += bool(author)
                elif kind == 'PrintText':
                    if text != '"    wait:true waitInput:false' or author:
                        raise ValueError('New PrintText variant')
                    anomalies.append((name, line, text))
                    counts['print_text'] += 1
                else:
                    target = d['GotoPath']['value']['value']
                    if target.get('name') or target['value'] not in labels:
                        raise ValueError('Invalid choice target')
                    if not opened:
                        group += 1
                        opened = True
                    groups[name, group] += 1
                    counts['choices'] += 1
                macros.update(NAME.findall(text + author))
                counts['full_name_pairs'] += len(PAIR.findall(text + author))
                if any((p in text for p in LITERAL_NAMES)):
                    if LITERAL_SOURCES.get((name, line)) != text:
                        raise ValueError('New literal name placeholder')
                    counts['literal_name_placeholders'] += 1
                counts['italic_records'] += '<i>' in text
                value = normalized(author, hero) + normalized(text, hero)
                if not value.strip():
                    raise ValueError('Unexpected empty rendered text')
                rows.append({'output_line': len(rows) + 1, 'script': name, 'source_line': line, 'kind': kind, 'text': value, 'source_text': text, 'source_author': author})
                volumes[name.split('_')[1]] += 1
            elif kind == 'Goto':
                p = d['Path']['value']['value']
                if p.get('name') or p['value'] not in labels:
                    raise ValueError('Invalid local jump')
            elif kind == 'Stop':
                opened = False
        if opened:
            raise ValueError('Unclosed choice group')
    if len(groups) != 795 or counts['choices'] != 2219:
        raise ValueError('Choice profile changed')
    if counts['source_CMsg'] != 106158 or counts['empty_CMsg'] != 9 or counts['print_text'] != 2:
        raise ValueError('Message accounting changed')
    if counts['literal_name_placeholders'] != 2:
        raise ValueError('Literal name-placeholder profile changed')
    if {(s, l) for s, l, t in anomalies} != {('astoria_cerberus_s2_ep2', 1042), ('astoria_cyprin_s2_ep1', 2404)}:
        raise ValueError('PrintText anomaly set changed')
    summaries = cache['summaries'][0]
    for index, text in enumerate(summaries['en']):
        if not text.strip():
            raise ValueError('Empty narrative summary')
        rows.append({'output_line': len(rows) + 1, 'script': 'StaticChapterSummary.en', 'source_line': index, 'kind': 'summary', 'text': normalized(text, hero), 'source_text': text, 'source_author': ''})
    if len(summaries['en']) != len(nt['StaticStoryList']['rows']):
        raise ValueError('Summary story-row correspondence')
    total = counts['messages'] + counts['print_text'] + counts['choices'] + 67
    if len(rows) != total:
        raise ValueError('Output accounting mismatch')
    summary = {'registered_scripts': len(ordered), 'rows': len(rows), **dict(counts), 'choice_groups': len(groups), 'choice_group_sizes': dict(collections.Counter(groups.values())), 'narrative_summaries': 67, 'multi_segment_pages': 0, 'name_macros': dict(macros), 'hero': hero, 'excluded_scripts': excluded, 'legacy_ja_summaries': 48, 'ui_prompt_sources': excluded_prompts, 'empty_sources': empty, 'source_anomalies': anomalies, 'volumes': dict(volumes), 'dialogue_config': config, 'unity': cache['versions'], 'main_sha256': MAIN_HASH, 'metadata_sha256': META_HASH, 'unresolved': 0}
    return (rows, summary)
