# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Export the Japanese RPG Maker MV scenario from validated EVB members."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
TITLE = 'AIは砂漠のバラの夢を視る'
COLOR = re.compile('\\\\C\\[(?:0|1|2|6|10|18)\\]', re.I)
NAME_LINE = re.compile('\\\\C\\[1\\](.+?)\\\\C\\[[06]\\](.*)', re.I)
CHOICE_BADGE = re.compile('\\\\C\\[18\\](?:NEW!|Update!)$', re.I)
SKIP_MESSAGES = {(5, 1, 1, 319), (6, 1, 1, 466), (7, 1, 1, 583), (10, 1, 1, 14), (17, 1, 1, 578), (30, 1, 1, 152), (62, 3, 1, 172), (25, 2, 1, 158), (33, 1, 1, 80), (80, 2, 1, 66)}

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def message(raw):
    cleaned = [COLOR.sub('', line).replace('\\{', '') for line in raw]
    match = NAME_LINE.fullmatch(raw[0])
    if match and (not match[1].endswith('：')):
        speaker, tail = match.groups()
        if tail and (not re.fullmatch('【5-[1-5]】', tail)):
            raise ValueError(f'Unexpected speaker suffix: {tail!r}')
        speech = ''.join(cleaned[1:])
        if not speech.strip():
            raise ValueError('Empty spoken message after the speaker line')
        if not speech.lstrip().startswith(('「', '（', '『')):
            speech = f'「{speech}」'
        return (speaker + tail + speech, 'spoken')
    return (''.join(cleaned), 'label' if match else 'message')

def extract(members, notes, output, audit):
    data = members / 'data'
    infos = {info['id']: info for info in read_json(data / 'MapInfos.json') if info}
    system = read_json(data / 'System.json')
    map_names = {path.stem for path in data.glob('Map[0-9][0-9][0-9].json')}
    if system['gameTitle'] != TITLE or system['startMapId'] != 3:
        raise ValueError('Unexpected game or starting map')
    if map_names != {f'Map{mid:03d}' for mid in infos}:
        raise ValueError('MapInfos does not match the EVB members')
    maps = {mid: read_json(data / f'Map{mid:03d}.json') for mid in infos}
    plugin_js = (members / 'js' / 'plugins.js').read_text(encoding='utf-8')
    plugins = json.loads(plugin_js[plugin_js.index('['):].strip().removesuffix(';'))
    message_plugin = next((plugin for plugin in plugins if plugin['name'] == 'YEP_MessageCore'))
    if not message_plugin['status'] or any((message_plugin['parameters'][key] != value for key, value in (('Default Rows', '4'), ('Default Width', '960'), ('Word Wrapping', 'false')))):
        raise ValueError('Unexpected message plugin settings')
    stats = Counter(maps=len(maps))
    by_map = defaultdict(list)
    titles = {}
    skipped = []
    seen_skips = set()

    def process(source, event, page, commands):
        stats['pages'] += 1
        mid = source if isinstance(source, int) else None
        cursor = 0
        while cursor < len(commands):
            code = commands[cursor]['code']
            parameters = commands[cursor]['parameters']
            loc = (source, event, page, cursor)
            cursor += 1
            if code in (105, 401, 405, 355, 655):
                raise ValueError(f'Unexpected or orphaned text/display command: {loc} {code}')
            if code == 356 and parameters not in (['DISABLE_FAST_FORWARD'], ['ENABLE_FAST_FORWARD']):
                raise ValueError(f'Unexpected plugin command: {loc}')
            if code == 101:
                raw = []
                while cursor < len(commands) and commands[cursor]['code'] == 401:
                    raw.append(commands[cursor]['parameters'][0])
                    cursor += 1
                stats['source_messages'] += 1
                stats['source_401'] += len(raw)
                if not 1 <= len(raw) <= 4:
                    raise ValueError(f'Unexpected message row count: {loc}')
                for line in raw:
                    controls_removed = COLOR.sub('', line).replace('\\{', '')
                    if '\\' in controls_removed or any((ord(c) < 32 for c in line)):
                        raise ValueError(f'Unexpected message controls: {loc}')
                text, kind = message(raw)
                if not text.strip():
                    stats['empty_messages'] += 1
                    continue
                if mid in (1, 2) or loc in SKIP_MESSAGES:
                    if loc in SKIP_MESSAGES:
                        seen_skips.add(loc)
                    stats['excluded_messages'] += 1
                    skipped.append([loc, text])
                    continue
                if mid is not None and mid >= 86:
                    label = text.strip()
                    if not re.fullmatch('◆(?:序|[１２３４５])章\\d{2}\\u3000.*◆', label):
                        stats['excluded_panel_messages'] += 1
                        skipped.append([loc, text])
                        continue
                    target = next((item['parameters'][1] for item in commands[cursor:] if item['code'] == 201 and item['parameters'][0] == 0), None)
                    if target not in maps:
                        raise ValueError(f'Chapter title has no map transfer: {loc}')
                    entry = titles.setdefault((target, label), {})
                    entry.setdefault('loc', loc)
                    entry.setdefault('kind', 'title')
                    entry.setdefault('text', label)
                    entry.setdefault('copies', []).append(loc)
                    stats['panel_title_messages'] += 1
                    continue
                by_map[source].append(dict(loc=loc, kind=kind, text=text, raw=raw))
                stats['included_messages'] += 1
                stats[kind] += 1
            elif code == 102:
                stats['source_choice_groups'] += 1
                options = parameters[0]
                for index, option in enumerate(options):
                    stats['source_options'] += 1
                    if source == 'CommonEvents' or mid in (2, 4, 39) or (mid is not None and mid >= 86) or (mid == 36 and loc[-1] == 14 and (index < 2)) or (loc == (27, 2, 1, 295) and index == 1 and (option == '#')):
                        stats['excluded_options'] += 1
                        skipped.append([(*loc, index), option])
                        continue
                    text = COLOR.sub('', CHOICE_BADGE.sub('', option))
                    if not text.strip() or '\\' in text or any((ord(c) < 32 for c in text)):
                        raise ValueError(f'Unexpected choice text: {loc}')
                    by_map[source].append(dict(loc=(*loc, index), kind='choice', text=text, raw=option))
                    stats['choice'] += 1
    for mid, obj in maps.items():
        for event in filter(None, obj['events']):
            for page, entry in enumerate(event['pages'], 1):
                process(mid, event['id'], page, entry['list'])
    for source in ('CommonEvents', 'Troops'):
        for event in filter(None, read_json(data / f'{source}.json')):
            for page, entry in enumerate(event.get('pages', [event]), 1):
                process(source, event['id'], page, entry['list'])
    if seen_skips != SKIP_MESSAGES or any((by_map[key] for key in ('CommonEvents', 'Troops'))):
        raise ValueError('Exclusion scope or supplementary event contents have changed')
    title_targets = defaultdict(list)
    for (target, label), entry in sorted(titles.items(), key=lambda pair: pair[0][1]):
        if target == 18 and label.startswith('◆４章'):
            target = 52
        elif target == 60 and label.startswith('◆４章11'):
            target = 74
        title_targets[target].append(entry)
    order = sorted(infos, key=lambda mid: infos[mid]['order'])
    order.remove(69)
    order.insert(order.index(53) + 1, 69)
    order.remove(74)
    order.insert(order.index(60), 74)
    exported = [entry for mid in order for entry in (*title_targets[mid], *by_map[mid])]
    stats['title'] = len(titles)
    note_lines = notes.read_text(encoding='cp932').splitlines()
    start = note_lines.index('【あらすじ】')
    end = note_lines.index('【ゲームプレイ時の補足・注意事項】')
    for index in range(start, end):
        if note_lines[index].strip():
            exported.append(dict(loc=[notes.name, index + 1], kind='supplement', text=note_lines[index]))
            stats['supplement'] += 1
    stats['rows'] = len(exported)
    if stats['source_messages'] != sum((stats[key] for key in ('included_messages', 'empty_messages', 'excluded_messages', 'panel_title_messages', 'excluded_panel_messages'))) or stats['source_options'] != stats['choice'] + stats['excluded_options']:
        raise ValueError('Incomplete source coverage')
    if stats['rows'] != sum((stats[key] for key in ('included_messages', 'title', 'choice', 'supplement'))):
        raise ValueError('Output count does not reconcile')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as handle:
        handle.writelines((entry['text'] + '\n' for entry in exported))
    if audit:
        with audit.open('w', encoding='utf-8', newline='\n') as handle:
            json.dump(dict(stats=stats, rows=exported, skipped=skipped), handle, ensure_ascii=False, indent=2)
            handle.write('\n')
    print(json.dumps(stats, ensure_ascii=False))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('members', type=Path)
    parser.add_argument('notes', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--audit', type=Path)
    args = parser.parse_args()
    extract(args.members, args.notes, args.output, args.audit)
