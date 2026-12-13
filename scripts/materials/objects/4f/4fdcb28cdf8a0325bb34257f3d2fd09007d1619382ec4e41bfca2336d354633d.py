from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import re
import sqlite3
import unicodedata
from collections import defaultdict
from pathlib import Path
import UnityPy
WORK = Path(_ptp_config.value('input_dde9aaf631'))
SOURCE = WORK / 'source-libHac-extract' / '0100E81024F40000' / 'romfs' / 'Data' / 'StreamingAssets' / 'scenario'
OUTPUT = WORK / 'audit' / 'aoc_translation_sources_20261204.json'
DATABASES = {'HOOK': WORK / 'translation-db' / '[HOOK]Le Mirage Mystique.sqlite', 'OCR': WORK / 'translation-db' / '[OCR]Le Mirage Mystique.sqlite'}

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def decode_text_asset(script: str | bytes) -> str:
    if isinstance(script, bytes):
        return script.decode('utf-8-sig')
    return script.lstrip('\ufeff')

def normalize(value: str) -> str:
    return ''.join((ch for ch in unicodedata.normalize('NFKC', value) if not ch.isspace()))

def remove_block_comments(lines: list[str]) -> list[str]:
    """Keep only source text outside /* ... */ comments, line by line."""
    output = []
    in_comment = False
    for line in lines:
        kept = []
        cursor = 0
        while cursor < len(line):
            if in_comment:
                closing = line.find('*/', cursor)
                if closing < 0:
                    cursor = len(line)
                else:
                    in_comment = False
                    cursor = closing + 2
            else:
                opening = line.find('/*', cursor)
                if opening < 0:
                    kept.append(line[cursor:])
                    cursor = len(line)
                else:
                    kept.append(line[cursor:opening])
                    in_comment = True
                    cursor = opening + 2
        output.append(''.join(kept))
    return output

def read_translation_rows(db_path: Path) -> list[dict]:
    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute('SELECT id, source, machineTrans FROM artificialtrans').fetchall()
    finally:
        connection.close()
    result = []
    for row_id, source, machine_trans in rows:
        try:
            translation = json.loads(machine_trans).get('rengong')
        except (TypeError, json.JSONDecodeError):
            translation = None
        if isinstance(source, str) and isinstance(translation, str):
            result.append({'id': row_id, 'source': source, 'translation': translation, 'normalized': normalize(source)})
    return result

def main() -> None:
    db_rows = {name: read_translation_rows(path) for name, path in DATABASES.items()}
    exact_by_db: dict[str, dict[str, list[dict]]] = {}
    normalized_by_db: dict[str, dict[str, list[dict]]] = {}
    for name, rows in db_rows.items():
        exact: dict[str, list[dict]] = defaultdict(list)
        normalized: dict[str, list[dict]] = defaultdict(list)
        for row in rows:
            exact[row['source']].append(row)
            normalized[row['normalized']].append(row)
        exact_by_db[name] = exact
        normalized_by_db[name] = normalized
    bundles = []
    all_names: set[str] = set()
    for bundle_name in ('scenario_aoc01', 'scenario_aoc02'):
        bundle_path = SOURCE / bundle_name
        env = UnityPy.load(str(bundle_path))
        assets: dict[str, dict] = {}
        for obj in env.objects:
            if obj.type.name != 'TextAsset':
                continue
            tree = obj.read()
            text = decode_text_asset(tree.m_Script)
            assets[tree.m_Name] = {'path_id': obj.path_id, 'text': text}
        scenariolist = json.loads(assets['scenariolist']['text'])
        file_to_scenario = dict(zip(scenariolist['keys'], scenariolist['values']))
        data = json.loads(assets['ScenarioData']['text'])
        if len(data['target']) != 5:
            raise ValueError(f'unexpected target count in {bundle_name}')
        scenario_rows = []
        for target in data['target']:
            scenario_id = target['scenarioID']
            script_name = next((name for name, mapped_id in file_to_scenario.items() if mapped_id == scenario_id))
            source_script = assets[script_name]['text']
            source_lines = source_script.splitlines()
            visible_source_lines = remove_block_comments(source_lines)
            data_lines = target['scriptText_Line']
            if len(source_lines) != len(data_lines):
                raise ValueError(f'{bundle_name}/{script_name}: source line count differs from ScenarioData ({len(source_lines)} != {len(data_lines)})')
            if source_lines != data_lines:
                different = [i for i, (source_line, data_line) in enumerate(zip(source_lines, data_lines)) if source_line != data_line]
                raise ValueError(f'{bundle_name}/{script_name}: line mirror differs at {different[:5]}')
            starts = target['loadLine']
            texts = target['text']
            names = target['talkName']
            selections = target['selText']
            if len(starts) != len(texts) + 1:
                raise ValueError(f'{bundle_name}/{script_name}: loadLine/text alignment invalid')
            if len(names) != len(texts) and len(names) != len(texts) + 1:
                raise ValueError(f'{bundle_name}/{script_name}: talkName/text alignment invalid')
            rows = []
            for index, source_text in enumerate(texts):
                start = starts[index]
                end = starts[index + 1]
                source_name = names[index] if index < len(names) else ''
                source_selection = selections[index] if index < len(selections) else ''
                source_segment = source_lines[start:end]
                text_lines = source_text.split('\n') if source_text else []
                if source_name:
                    visible_lines = source_segment[1:1 + len(text_lines)]
                    name_line = source_segment[0]
                else:
                    visible_lines = source_segment[:len(text_lines)]
                    name_line = ''
                if source_name and name_line != source_name:
                    if source_name != '【ボイス数】':
                        raise ValueError(f'{bundle_name}/{script_name} row {index}: name line does not match talkName')
                if text_lines and visible_lines != text_lines and (source_name != '【ボイス数】'):
                    raise ValueError(f'{bundle_name}/{script_name} row {index}: display text does not match source lines')
                segment_outside_comments = visible_source_lines[start:end]
                is_visible = source_name != '【ボイス数】' and any((line.strip() for line in segment_outside_comments))
                candidates = {}
                for db_name in DATABASES:
                    exact = exact_by_db[db_name].get(source_text, [])
                    normalized = normalized_by_db[db_name].get(normalize(source_text), [])
                    candidates[db_name] = {'exact': [{'id': row['id'], 'translation': row['translation']} for row in exact], 'normalized': [{'id': row['id'], 'translation': row['translation']} for row in normalized]}
                row = {'index': index, 'source_text': source_text, 'source_talk_name': source_name, 'source_selection': source_selection, 'line_start': start, 'line_end': end, 'source_visible_lines': visible_lines, 'text_newlines': source_text.count('\n'), 'visible': is_visible, 'db_candidates': candidates}
                rows.append(row)
                if source_name and is_visible:
                    all_names.add(source_name)
            scenario_rows.append({'scenario_id': scenario_id, 'script_asset': script_name, 'source_script_sha256': sha256(source_script.encode('utf-8')), 'script_text': target['scriptText'], 'script_lines': source_lines, 'source_rows': rows})
        bundles.append({'name': bundle_name, 'source_sha256': sha256(bundle_path.read_bytes()), 'scenario_ids': [file_to_scenario[name] for name in scenariolist['keys']], 'assets': {name: {'path_id': asset['path_id'], 'length': len(asset['text']), 'sha256': sha256(asset['text'].encode('utf-8'))} for name, asset in assets.items()}, 'scenarios': scenario_rows})
    summary = {'bundle_count': len(bundles), 'scenario_count': sum((len(bundle['scenarios']) for bundle in bundles)), 'display_record_count': sum((len(scenario['source_rows']) for bundle in bundles for scenario in bundle['scenarios'])), 'nonempty_text_record_count': sum((bool(row['source_text']) for bundle in bundles for scenario in bundle['scenarios'] for row in scenario['source_rows'])), 'visible_nonempty_record_count': sum((bool(row['source_text']) and row['visible'] for bundle in bundles for scenario in bundle['scenarios'] for row in scenario['source_rows'])), 'nonvisible_metadata_record_count': sum((bool(row['source_text']) and (not row['visible']) for bundle in bundles for scenario in bundle['scenarios'] for row in scenario['source_rows'])), 'unique_nonempty_japanese_display_texts': len({row['source_text'] for bundle in bundles for scenario in bundle['scenarios'] for row in scenario['source_rows'] if row['source_text'] and row['visible']}), 'unique_talk_names': sorted(all_names), 'database_unique_exact_matches': {db_name: sum((len(row['db_candidates'][db_name]['exact']) == 1 for bundle in bundles for scenario in bundle['scenarios'] for row in scenario['source_rows'] if row['source_text'] and row['visible'])) for db_name in DATABASES}, 'database_unique_normalized_matches': {db_name: sum((len(row['db_candidates'][db_name]['normalized']) == 1 for bundle in bundles for scenario in bundle['scenarios'] for row in scenario['source_rows'] if row['source_text'] and row['visible'])) for db_name in DATABASES}}
    output = {'summary': summary, 'bundles': bundles}
    OUTPUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f'output={OUTPUT}')
if __name__ == '__main__':
    main()
