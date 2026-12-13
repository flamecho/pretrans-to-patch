# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Verified English Naninovel story resources in Love & Legends Switch v0."""
import collections, hashlib, json, re
from pathlib import Path
import UnityPy
from _lib.ukkari import Catalog, CONFIG_ROOT, commands
from _lib.tokuso import summary_arrays, target
ROUTES = ('august', 'saerys', 'altea', 'reiner', 'iseul', 'helena', 'alain')
PROLOGUE = 'legends_prologue_prologue_ep1'
DISPLAY = {'CMsg', 'AddChoice'}
RETAIN = DISPLAY | {'Goto', 'Stop', 'CEnd', 'LabelScriptLine', 'CommentScriptLine'}
MACROS = {'{G_FamilyNameen}', '{G_GivenNameen}'}

def compact(data):
    out = {}
    for k, v in data.items():
        if isinstance(v, dict) and 'hasValue' in v:
            if not v['hasValue']:
                out[k] = {'hasValue': 0}
            else:
                out[k] = {'hasValue': 1, 'value': v['value']}
                d = v.get('dynamicValue', {})
                if d.get('ValueText') or d.get('Expressions'):
                    out[k]['dynamicValue'] = {k: d[k] for k in ('ValueText', 'Expressions')}
        else:
            out[k] = v
    return out

def load(root):
    root = Path(root)
    rom = root / 'romfs'
    catalog = Catalog(rom)
    paths = {p for p in catalog.ids if p.endswith('.nani') or '/Static/' in p or ('/Configuration/' in p and p.endswith('.asset'))}
    scripts = {}
    tables = {}
    counts = collections.Counter()
    versions = set()
    other = []
    sources = []
    for i, b in enumerate(catalog.bundles(paths)):
        source = rom / 'Data/StreamingAssets/aa/Switch' / b
        raw = source.read_bytes()
        sources.append((b, hashlib.sha256(raw).hexdigest()))
        env = UnityPy.load(raw)
        versions.update((str(a.unity_version) for a in env.assets))
        for path, obj in env.container.items():
            if path not in paths:
                continue
            tree = obj.read_typetree()
            if path.endswith('.nani'):
                name = tree['m_Name']
                events = []
                if path.rsplit('/', 1)[-1] != name + '.nani' or name in scripts:
                    raise ValueError('Invalid Script identity')
                for line, kind, data in commands(tree):
                    counts[kind] += 1
                    if kind in RETAIN:
                        events.append((line, kind, compact(data)))
                    else:
                        strings = {k: v for k, v in compact(data).items() if isinstance(v, dict) and v.get('hasValue') and isinstance(v.get('value'), str) and v['value']}
                        if strings:
                            other.append({'name': name, 'line': line, 'kind': kind, 'fields': strings})
                visible = sum((r['type']['class'] in DISPLAY for r in tree['references']['RefIds']))
                if visible != sum((k in DISPLAY for _, k, _ in events)):
                    raise ValueError('Unconsumed display reference')
                scripts[name] = {'path': path, 'events': events, 'visible': visible}
            else:
                if path in tables:
                    raise ValueError('Duplicate indexed table')
                tables[path] = tree
        if (i + 1) % 10 == 0:
            print('Read bundles:', i + 1, flush=True)
    if {s['path'] for s in scripts.values()} | set(tables) != paths:
        raise ValueError('Catalog coverage mismatch')
    (_, summaries), _ = summary_arrays(rom, ['summariesJa', 'summariesEn'])
    from .love_legends_native import read
    return {'scripts': scripts, 'tables': tables, 'counts': dict(counts), 'other': other, 'versions': sorted(versions), 'sources': sources, 'summaries': summaries, 'native': read(root)}

def parameter(data, field):
    p = data.get(field, {})
    if not p.get('hasValue'):
        return ''
    d = p.get('dynamicValue', {})
    value = d.get('ValueText') or p.get('value', '')
    if not isinstance(value, str):
        raise ValueError('Non-string text parameter')
    if set(d.get('Expressions', [])) - MACROS:
        raise ValueError('Unrecognized expression')
    if set(re.findall('\\{[^{}]*\\}', value)) - MACROS:
        raise ValueError('Unrecognized text macro')
    return value

def assemble(cache, policy, hero):
    if policy not in {'templates', 'hero'}:
        raise ValueError('Explicit name policy required')
    if policy == 'hero' and (not hero.strip() or any((ord(c) < 32 or c in '{}' for c in hero))):
        raise ValueError('Invalid protagonist name')
    expected = {PROLOGUE} | {f'legends_{r}_s{s}_ep{ep}' for r in ROUTES for s in range(1, 6) for ep in range(1, 13)}
    if set(cache['scripts']) != expected | {'sandbox'}:
        raise ValueError('Unexpected Script set')
    native = cache['native']
    reg = native['script']
    if len(reg) != 1685 or reg[0] != 'ssssi':
        raise ValueError('Script table layout changed')
    script_rows = [reg[i:i + 4] for i in range(1, len(reg), 4)]
    order = [r[0] for r in script_rows]
    if len(set(order)) != 421 or set(order) != expected:
        raise ValueError('Script registration mismatch')
    for name, season, episode, extra in script_rows:
        if name == PROLOGUE:
            if (season, episode, extra) != ('Prologue', 'Episode 1', ''):
                raise ValueError('Prologue metadata changed')
        else:
            m = re.fullmatch('legends_([a-z]+)_s([1-5])_ep(\\d+)', name)
            if (season, episode, extra) != (f'Season {m[2]}', f'Episode {m[3]}', ''):
                raise ValueError('Episode metadata mismatch')
    story = native['story']
    if len(story) != 721 or story[0] != 's' * 20 or {s for s in story[1:] if s} != expected:
        raise ValueError('StoryList registration mismatch')
    if native['characters'] != ['ss', '', ''] + [v for r in ROUTES for v in (r.title(), r.title())]:
        raise ValueError('Character registration changed')
    chapter = native['chapter']
    if len(chapter) != 73 or chapter[0] != 'sis':
        raise ValueError('Chapter layout changed')
    chapter_rows = [chapter[i:i + 2] for i in range(1, len(chapter), 2)]
    summaries = cache['summaries']
    if len(summaries['summariesJa']) != 36 or any(summaries['summariesJa']) or len(summaries['summariesEn']) != 36:
        raise ValueError('Summary language set changed')
    if [text for name, text in chapter_rows] != summaries['summariesEn']:
        raise ValueError('Native and displayed summaries differ')
    if {n for n, t in chapter_rows} != {PROLOGUE} | {f'legends_{r}_s{s}_ep1' for r in ROUTES for s in range(1, 6)}:
        raise ValueError('Chapter registration mismatch')
    printers = cache['tables'][CONFIG_ROOT + 'TextPrintersConfiguration.asset']
    meta = printers['Metadata']
    dialogue = meta['metas'][meta['ids'].index('Dialogue')]
    config = {k: dialogue[k] for k in ('AutoReset', 'AutoWait', 'AutoLineBreak', 'AuthoredTemplate')}
    if printers['DefaultPrinterId'] != 'Dialogue' or config != {'AutoReset': 1, 'AutoWait': 1, 'AutoLineBreak': 0, 'AuthoredTemplate': ''}:
        raise ValueError('Unverified display configuration')
    if cache['tables'][CONFIG_ROOT + 'CustomVariablesConfiguration.asset']['PredefinedVariables']:
        raise ValueError('Name initialization changed')
    rows = []
    counts = collections.Counter()
    blank = []
    groups = collections.Counter()
    macros = collections.Counter()
    authors = collections.Counter()
    anomalies = []
    per_script = []

    def render(value):
        if policy == 'hero':
            value = re.sub('\\{G_GivenNameen\\} \\{G_FamilyNameen\\}', lambda _: hero, value)
            for macro in MACROS:
                value = value.replace(macro, hero)
        return value.replace('\r\n', '').replace('\r', '').replace('\n', '')
    for name in order:
        script = cache['scripts'][name]
        events = script['events']
        labels = {d['labelText'] for _, k, d in events if k == 'LabelScriptLine'}
        if len(labels) != sum((k == 'LabelScriptLine' for _, k, _ in events)):
            raise ValueError('Duplicate local label')
        character = next((d['commentText'] for _, k, d in events if k == 'CommentScriptLine' and d['commentText'].startswith('CharacterName'))).split(' ', 1)[1].strip()
        role = 'prologue' if name == PROLOGUE else name.split('_')[1]
        if character.lower() != role:
            raise ValueError('Script character declaration mismatch')
        group = 0
        choice_open = False
        first = len(rows) + 1
        for line, kind, data in events:
            counts[kind] += 1
            if kind in DISPLAY:
                spot = data['playbackSpot']
                if spot['scriptName'] != name or spot['lineIndex'] != line or data['ConditionalExpression']['hasValue']:
                    raise ValueError('Unverified display source')
                text = parameter(data, 'Text' if kind == 'CMsg' else 'ChoiceSummary')
                author = parameter(data, 'AuthorId') if kind == 'CMsg' else ''
                macros.update(re.findall('\\{[^{}]*\\}', text + author))
                if kind == 'CMsg':
                    for field in ('PrinterId', 'ResetPrinter', 'DefaultPrinter', 'WaitForInput', 'LineBreaks'):
                        if data[field]['hasValue']:
                            raise ValueError('Unverified display override')
                    if not text.strip():
                        if text != ' ' or author:
                            raise ValueError('Unverified empty display')
                        blank.append((name, line))
                        continue
                    authors[author] += bool(author)
                else:
                    external, label = target(data, 'GotoPath')
                    if external or label not in labels:
                        raise ValueError('Invalid choice target')
                    if not choice_open:
                        group += 1
                        choice_open = True
                    groups[name, group] += 1
                value = render(author) + render(text)
                if not value.strip() or any((ord(c) < 32 for c in value)):
                    raise ValueError('Unresolved display control')
                counts['message_rows' if kind == 'CMsg' else 'choice_rows'] += 1
                rows.append({'text': value, 'script': name, 'line': line, 'kind': kind, 'source_text': text, 'source_author': author})
                if '\\' in text or '\\' in author:
                    anomalies.append((name, line, 'literal backslash', text))
            elif kind == 'Goto':
                external, label = target(data, 'Path')
                if external or label not in labels:
                    raise ValueError('Invalid local jump')
            elif kind == 'Stop':
                choice_open = False
        if choice_open:
            raise ValueError('Unclosed choice group')
        per_script.append({'name': name, 'first_line': first, 'rows': len(rows) - first + 1})
    for (name, _), text in zip(chapter_rows, summaries['summariesEn']):
        rows.append({'text': render(text), 'script': 'ChapterSummary', 'line': name, 'kind': 'summary', 'source_text': text, 'source_author': ''})
    for i, row in enumerate(rows, 1):
        row['output_line'] = i
    summary = {'rows': len(rows), 'scripts': 421, 'routes': list(ROUTES), 'language': 'English', 'display': config, 'source_counts': dict(counts), 'blank_messages': blank, 'summary_rows': 36, 'macros': dict(macros), 'choice_groups': len(groups), 'choice_group_sizes': dict(collections.Counter(groups.values())), 'name_policy': policy, 'hero': hero if policy == 'hero' else None, 'authors': dict(authors), 'literal_backslashes': anomalies, 'per_script': per_script, 'debug_messages': sum((k == 'CMsg' for _, k, _ in cache['scripts']['sandbox']['events']))}
    if counts['CMsg'] != counts['message_rows'] + len(blank) or counts['AddChoice'] != counts['choice_rows'] or len(rows) != counts['message_rows'] + counts['choice_rows'] + 36:
        raise ValueError('Source/output equation failed')
    return (rows, summary)
