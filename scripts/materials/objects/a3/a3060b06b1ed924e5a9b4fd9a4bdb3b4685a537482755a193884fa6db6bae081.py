# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""光の姫 魔法綺譚: validated RPG Maker MV event-text extraction.

Usage: hikarinohime_extract.py unpacked_directory output.txt [--audit directory]
Use evb_rpgmaker_unpack.py to obtain the uncompressed data and JS members.
This entry is specific to the verified release and rejects changed display
plugins, maps, dynamic text, page sizes, and unreviewed textual battle pages.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
EXPECTED_PLUGINS = {'ScreenResolution', 'UTA_CommonSave', 'UTA_MessageSkip', 'SaveFileExtras', 'CustomizeMaxSaveFile'}
UI_COMMANDS = {(3, 4, 1, 151): 'save-screen notice', (5, 1, 1, 33): 'interaction instruction before opening a door', (6, 1, 1, 431): 'save-screen notice', (21, 1, 1, 60): 'bad-ending completion and unlock notice', (30, 1, 1, 135): 'route completion/save notice', (39, 1, 1, 216): 'bad-ending completion and unlock notice', (45, 3, 1, 155): 'route completion/save notice', (50, 1, 1, 9): 'stock treasure/gold acquisition message', (62, 1, 1, 52): 'bad-ending completion and unlock notice', (67, 2, 1, 136): 'route completion/save notice', (77, 1, 1, 153): 'bad-ending completion and unlock notice', (88, 1, 1, 34): 'route completion/save notice', (91, 1, 1, 101): 'bonus completion/save notice'}

def load_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def emit_text(text, source, changes):
    if '\\' in text or any((ord(c) < 32 for c in text)):
        raise ValueError(f'Unreviewed dynamic text/control: {source}: {text!r}')
    match = re.match('^([ \\u3000]*)【([^】]+)】(?=[「（『])', text)
    if match:
        changes.append({'source': source, 'label': match[2], 'original': text[:match.end()], 'replacement': match[1] + match[2]})
        text = match[1] + match[2] + text[match.end():]
    return text

def extract(root, output, audit=None):
    root, output = (Path(root), Path(output))
    data = {p.name: load_json(p) for p in (root / 'data').glob('*.json')}
    system = data['System.json']
    if system['gameTitle'] != '光の姫 魔法綺譚':
        raise ValueError('Unexpected game title')
    mapinfos = [v for v in data['MapInfos.json'] if v]
    mapids = {v['id'] for v in mapinfos}
    actual_maps = {int(name[3:-5]) for name in data if re.fullmatch('Map\\d+\\.json', name)}
    if mapids != actual_maps or mapids != set(range(1, 92)):
        raise ValueError(f'Map coverage mismatch: {mapids ^ actual_maps}')
    plugins_js = (root / 'js/plugins.js').read_text(encoding='utf-8-sig')
    plugins = json.loads(plugins_js.split('var $plugins =', 1)[1].strip().rstrip(';'))
    active = {p['name'] for p in plugins if p['status']}
    if active != EXPECTED_PLUGINS:
        raise ValueError(f'Changed active plugins: {active}')
    resolution = next((p['parameters'] for p in plugins if p['name'] == 'ScreenResolution'))
    if resolution != {'Screen Width': '1008', 'Screen Height': '624'}:
        raise ValueError('Changed display resolution')
    lines, records, exclusions, names = ([], [], [], [])
    stats = collections.Counter()
    rows_per_box = collections.Counter()
    commands = collections.Counter()
    source_lists = []
    troops = {v['id']: v for v in data['Troops.json'] if v}
    consumed_troop_text = set()
    seen_ui_commands = set()
    map_name_commands = []

    def append(text, source, kind, **extra):
        if not text.strip(' \u3000'):
            stats['empty_messages'] += 1
            records.append({'source': source, 'kind': 'empty', **extra})
            return
        text = emit_text(text, source, names)
        lines.append(text)
        records.append({'source': source, 'kind': kind, 'line': len(lines), 'text': text, **extra})
        stats[kind] += 1

    def process_list(lst, prefix, context):
        source_lists.append(prefix)
        code_counts = collections.Counter((c['code'] for c in lst))
        commands.update(code_counts)
        i = 0
        while i < len(lst):
            cmd = lst[i]
            code = cmd['code']
            source = f'{prefix}:C{i}'
            if code == 281:
                map_name_commands.append((source, cmd['parameters'][0]))
            if code in (105, 405, 355, 655, 356):
                raise ValueError(f'Unreviewed text/script handler: {source}: {code}')
            if code == 101:
                j, rows = (i + 1, [])
                while j < len(lst) and lst[j]['code'] == 401:
                    rows.append(lst[j]['parameters'][0])
                    j += 1
                if not 1 <= len(rows) <= 4:
                    raise ValueError(f'Unreviewed page capacity: {source}: {len(rows)}')
                rows_per_box[len(rows)] += 1
                stats['source_messages'] += 1
                stats['source_message_rows'] += len(rows)
                text = ''.join(rows)
                reason = None
                if context[0] == 'common' and context[1] == 4:
                    reason = 'route selection, retry and achievement UI'
                elif context[0] == 'map':
                    mid, eid, page = context[1:]
                    key = (mid, eid, page, i)
                    if key in UI_COMMANDS:
                        reason = UI_COMMANDS[key]
                        seen_ui_commands.add(key)
                    elif mid == 9 and eid in (1, 2):
                        reason = 'save/movie/title menu or input help'
                    elif mid == 31:
                        reason = 'bonus unlock crystal status/instruction or retry UI'
                if reason:
                    stats['excluded_messages'] += 1
                    stats['excluded_message_rows'] += len(rows)
                    exclusions.append({'source': source, 'kind': 'message', 'reason': reason, 'rows': rows})
                else:
                    append(text, source, 'message', rows=rows, parameters=cmd['parameters'])
                    if context[0] == 'troop':
                        consumed_troop_text.add((context[1], context[2], i))
                        stats['battle_messages'] += 1
                i = j
                continue
            if code == 401:
                raise ValueError(f'Orphan message row: {source}')
            if code == 102:
                choices = cmd['parameters'][0]
                stats['source_choice_groups'] += 1
                stats['source_options'] += len(choices)
                excluded = context[0] == 'common' and context[1] == 4 or (context[0] == 'map' and (context[1] == 9 and context[2] == 1 or context[1] == 31))
                if excluded:
                    stats['excluded_choice_groups'] += 1
                    stats['excluded_options'] += len(choices)
                    exclusions.append({'source': source, 'kind': 'choice', 'reason': 'route/system/retry menu', 'choices': choices})
                else:
                    stats['choice_groups'] += 1
                    for index, text in enumerate(choices):
                        append(text, f'{source}:O{index}', 'option')
            if code == 301:
                if cmd['parameters'][0] != 0:
                    raise ValueError(f'Dynamic troop selection: {source}')
                troop = troops[cmd['parameters'][1]]
                for page, battle_page in enumerate(troop['pages'], 1):
                    process_list(battle_page['list'], f"T{troop['id']}:P{page}", ('troop', troop['id'], page))
            i += 1
    ordered_maps = sorted(mapinfos, key=lambda v: v['order'])
    if ordered_maps[0]['id'] != system['startMapId']:
        raise ValueError('Source scenario order no longer begins at the start map')
    for info in ordered_maps:
        mid = info['id']
        obj = data[f'Map{mid:03}.json']
        for event in obj['events']:
            if not event:
                continue
            for page, event_page in enumerate(event['pages'], 1):
                stats['map_event_pages'] += 1
                process_list(event_page['list'], f"M{mid}:E{event['id']}:P{page}", ('map', mid, event['id'], page))
    for event in data['CommonEvents.json']:
        if event:
            stats['common_events'] += 1
            process_list(event['list'], f"C{event['id']}", ('common', event['id']))
    troop_text = {(troop['id'], pno, i) for troop in troops.values() for pno, page in enumerate(troop['pages'], 1) for i, cmd in enumerate(page['list']) if cmd['code'] == 101}
    if consumed_troop_text != troop_text:
        raise ValueError(f'Unconsumed troop narrative: {troop_text - consumed_troop_text}')
    if seen_ui_commands != UI_COMMANDS.keys():
        raise ValueError(f'Changed precise UI source positions: {UI_COMMANDS.keys() - seen_ui_commands}')
    if len(map_name_commands) != 1 or map_name_commands[0] != ('M2:E1:P1:C0', 1):
        raise ValueError(f'Changed map-name display state: {map_name_commands}')
    if stats['source_messages'] != stats['message'] + stats['empty_messages'] + stats['excluded_messages']:
        raise AssertionError('Message classification did not close')
    if stats['source_options'] != stats['option'] + stats['excluded_options']:
        raise AssertionError('Choice classification did not close')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as handle:
        handle.write('\n'.join(lines) + '\n')
    summary = {'title': system['gameTitle'], 'map_files': len(actual_maps), 'data_files': len(data), 'troop_records': len(troops), 'troop_pages': sum((len(t['pages']) for t in troops.values())), 'map_order': [v['id'] for v in ordered_maps], 'stats': dict(stats), 'source_rows_per_box': dict(rows_per_box), 'commands': dict(commands), 'output_rows': len(lines), 'name_label_changes': names, 'active_plugins': sorted(active), 'hidden_map_display_names': [(v['id'], data[f"Map{v['id']:03}.json"]['displayName']) for v in mapinfos if data[f"Map{v['id']:03}.json"]['displayName']], 'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}
    if audit:
        audit = Path(audit)
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (audit / 'rows.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in records)), encoding='utf-8')
        (audit / 'exclusions.json').write_text(json.dumps(exclusions, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'rows': len(lines), 'stats': summary['stats'], 'name_labels': len(names), 'sha256': summary['output_sha256']}, ensure_ascii=False))
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root')
    parser.add_argument('output')
    parser.add_argument('--audit')
    args = parser.parse_args()
    extract(args.root, args.output, args.audit)
if __name__ == '__main__':
    main()
