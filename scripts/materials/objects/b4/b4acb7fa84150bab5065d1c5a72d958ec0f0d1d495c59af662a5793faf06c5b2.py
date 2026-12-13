raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import json
import re
import sqlite3
import sys
import unicodedata
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parent
PLAIN = WORK / 'plain'
AUDIT = WORK / 'audit'
DB = WORK / 'translations' / '雅恋～MIYAKO～ あわゆきのうたげ.sqlite'
sys.path.insert(0, _ptp_config.value('input_2ca8a1d48b'))
import sqparse
rows = sqlite3.connect(DB).execute('SELECT id, source, machineTrans, origin FROM artificialtrans').fetchall()

def normalize(value):
    value = re.sub('\\[[^\\]\\r\\n]*\\]', '', value)
    value = value.replace('$cf.playerName;', '彩雪').replace('彩雪○', '彩雪')
    value = value.replace('\r', '').replace('\n', '').replace('\t', '')
    value = unicodedata.normalize('NFKC', value)
    return ''.join((c for c in value if not c.isspace()))
index = {}
for rid, source, machine, origin in rows:
    try:
        target = json.loads(machine).get('rengong', '')
    except Exception:
        target = ''
    index.setdefault(normalize(source), []).append({'id': rid, 'source': source, 'translation': target, 'origin': origin})
items = []

def add(surface, location, source, context=None, lookup_source=None):
    probe = lookup_source if lookup_source is not None else source
    exact = []
    for rid, dbsource, machine, origin in rows:
        if dbsource == probe:
            try:
                target = json.loads(machine).get('rengong', '')
            except Exception:
                target = ''
            exact.append({'id': rid, 'source': dbsource, 'translation': target, 'origin': origin})
    found = exact if exact else index.get(normalize(probe), [])
    translations = sorted({entry['translation'] for entry in found if entry['translation']})
    items.append({'surface': surface, 'location': location, 'source': source, 'context': context, 'lookup_source': probe, 'match_type': 'exact' if exact else 'normalized' if found else 'missing', 'translation_candidates': found[:12], 'candidate_translation_count': len(translations)})

def load(rel):
    return json.loads((PLAIN / rel).read_text(encoding='utf-8'))
for key, source in load('config_psb/text.json').items():
    add('system_prompt', f'config/text.json:{key}', source, {'key': key})
replay = load('config_psb/kaifukuro.json').get('data', [])
for i, entry in enumerate(replay):
    if not isinstance(entry, dict):
        continue
    context = {'result': entry.get('result'), 'cg': entry.get('cg')}
    for field in ('title', 'text'):
        if isinstance(entry.get(field), str):
            add('replay_summary', f'config/kaifukuro.json:data[{i}].{field}', entry[field], context)
dictionary = load('config_psb/specialdictionary.json').get('dic', {}).get('data', [])
for i, entry in enumerate(dictionary):
    if not isinstance(entry, dict):
        continue
    key = entry.get('key')
    definition = entry.get('data')
    context = {'key': key, 'yomi': entry.get('yomi')}
    if isinstance(key, str):
        add('dictionary_term', f'config/specialdictionary.json:dic.data[{i}].key', key, context)
    if isinstance(entry.get('yomi'), str):
        add('dictionary_reading', f'config/specialdictionary.json:dic.data[{i}].yomi', entry['yomi'], context)
    if isinstance(key, str) and isinstance(definition, str) and definition.strip():
        clean_definition = re.sub('\\[[^\\]\\r\\n]*\\]', '', definition).replace('\r', '').replace('\n', '').replace('\t', '').strip()
        composite = f'【{key}】{clean_definition}'
        add('dictionary_entry', f'config/specialdictionary.json:dic.data[{i}]', definition, context, lookup_source=composite)
music = load('config_psb/specialmusic.json').get('music', {})
for i, entry in enumerate(music.get('list', [])):
    if isinstance(entry, dict) and isinstance(entry.get('title'), str):
        add('music_title', f'config/specialmusic.json:music.list[{i}].title', entry['title'], {'bgm': entry.get('bgm'), 'time': entry.get('time')})
scenes = load('scenario_psb/scenelist.json')
for i, entry in enumerate(scenes.get('list', [])):
    if isinstance(entry, dict) and isinstance(entry.get('title'), str):
        add('scene_title', f'scenario/scenelist.json:list[{i}].title', entry['title'], {'storage': entry.get('storage'), 'target': entry.get('target')})
voices = load('scenario_psb/charvoice.json')
for i, entry in enumerate(voices.get('list', [])):
    if isinstance(entry, dict) and isinstance(entry.get('name'), str):
        add('voice_name', f'scenario/charvoice.json:list[{i}].name', entry['name'], {'config': entry.get('config'), 'file': entry.get('file')})
nigou = load('config_psb/specialnigou.json')

def walk_strings(obj, path='$'):
    if isinstance(obj, str):
        if any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in obj)):
            add('hesokuri_ui', f'config/specialnigou.json:{path}', obj)
    elif isinstance(obj, list):
        for i, value in enumerate(obj):
            walk_strings(value, f'{path}[{i}]')
    elif isinstance(obj, dict):
        for key, value in obj.items():
            walk_strings(value, f'{path}.{key}')
walk_strings(nigou)
script_display = {'commanddialog.psb': {'open': [36, 37, 38]}, 'historydialog.psb': {'open': [19]}, 'namedialog.psb': {'open': [65, 66]}, 'selectdialog.psb': {'onSelect': [11, 13]}, 'override.psb': {'checkend': [12], 'syssave': [1, 4, 8, 9], 'gameMain': [13, 38]}, 'saveloaddialog.psb': {'open': [79, 83, 100, 105, 106, 110, 111], 'quickLoad': [5, 13], 'quickSave': [1, 4, 8, 11], 'autoSave': [8]}, 'savesystem.psb': {'doAutoLoad': [15, 16, 17], 'doAutoSave': [19, 23, 24, 25], 'signin': [28, 29, 30, 31], 'getSystemText': [12, 14, 17, 19, 21, 23], 'checkDiskCapacity': [4, 30]}, 'titledialog.psb': {'checkOk': [2]}}
for filename, functions in script_display.items():
    data = (PLAIN / 'script_psb' / filename).read_bytes()
    reader = sqparse.Reader(data, 10)
    root = sqparse.parse_func(reader)
    stack = [root]
    while stack:
        function = stack.pop()
        fname = function.name[1] if function.name and function.name[0] == 'str' else ''
        for idx in functions.get(fname, []):
            if idx < len(function.literals):
                kind, source = function.literals[idx]
                if kind == 'str':
                    add('system_or_menu_script', f'script/{filename}:{fname}.literal[{idx}]', source, {'function': fname})
        stack.extend(reversed(function.funcs))
summary = {'database_rows': len(rows), 'inventory_rows': len(items), 'surfaces': {}}
for surface in sorted({x['surface'] for x in items}):
    subset = [x for x in items if x['surface'] == surface]
    unique_sources = {x['source'] for x in subset}
    summary['surfaces'][surface] = {'records': len(subset), 'unique_strings': len(unique_sources), 'exact_matches': sum((x['match_type'] == 'exact' for x in subset)), 'normalized_matches': sum((x['match_type'] == 'normalized' for x in subset)), 'missing': sum((x['match_type'] == 'missing' for x in subset)), 'ambiguous_translation': sum((x['candidate_translation_count'] > 1 for x in subset))}
report = {'summary': summary, 'items': items}
(AUDIT / 'visible_surface_inventory.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False, indent=2))
