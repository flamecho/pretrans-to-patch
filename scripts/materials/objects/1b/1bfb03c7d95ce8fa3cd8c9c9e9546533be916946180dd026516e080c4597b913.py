"""Explicit display-label/UI inventory, retaining resource and branch identifiers."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import csv
import io
import json
import re
from hyakki_intake import REPORT, WORK, progress, save_json, save_jsonl, sha256
from hyakki_native_analysis import CODE, cstring, scan_strings
SOURCE_DIR = WORK / 'sources'
SIMPLIFY = str.maketrans('龍宮響蔵澤沢恵飛葉馬憂鴉學業', '龙宫响藏泽泽惠飞叶马忧鸦学业')

def native_labels():
    return json.loads((SOURCE_DIR / 'native_ui_translations.json').read_text(encoding='utf-8'))

def chapter_text(source: str, fixed: dict) -> str:
    if source in fixed:
        return fixed[source]
    target = source.translate(SIMPLIFY)
    assert not re.search('[\\u3041-\\u30fa]', target), source
    return target

def main():
    native = native_labels()
    labels = json.loads((SOURCE_DIR / 'display_label_translations.json').read_text(encoding='utf-8'))
    chapters = json.loads((SOURCE_DIR / 'chapter_translations.json').read_text(encoding='utf-8'))
    native_rows = []
    found = set()
    for row in scan_strings():
        if row['text'] not in native:
            continue
        source = row['text']
        target = native[source]
        assert len(source.encode('cp932')) == row['bytes']
        encoded_bound = sum((1 if ord(c) < 128 else 2 for c in target))
        assert encoded_bound <= row['bytes'], (source, target, encoded_bound, row['bytes'])
        assert re.findall('%[a-zA-Z]|\\$\\$\\$|\\$R\\$', source) == re.findall('%[a-zA-Z]|\\$\\$\\$|\\$R\\$', target)
        assert source.count('\n') == target.count('\n')
        native_rows.append({**row, 'translation': target, 'owned_bytes_including_nul': row['bytes'] + 1, 'provenance': 'Direct source-based UI translation; fixed native string slot.', 'category': 'default_name' if row['address'] in (1295784, 1295788) else 'character_name_table' if 1295804 <= row['address'] <= 1296044 else 'native_ui'})
        found.add(source)
    assert set(native) <= found, sorted(set(native) - found)
    save_json(REPORT / 'native_ui_translation_inventory.json', native_rows)
    known_people = {}
    for address in (1295804, 1295828, 1295860, 1295884, 1295916, 1295936, 1295960, 1295992):
        source = cstring(address)
        known_people[re.sub('\\s+', '', source)] = native[source].replace('\u3000', ' ')
    known_people['寒澤流'] = native[cstring(1295916)].replace('\u3000', ' ')
    events = [json.loads(line) for line in (REPORT / 'script_events.jsonl').read_text(encoding='utf-8').splitlines()]
    script_rows = []
    for event in events:
        attributes = event.get('attrs', {})
        if event['kind'] in ('MESSAGE', 'BACKLOG') and 'name' in attributes:
            source = attributes['name']
            if source in labels:
                target = labels[source]
            elif re.sub('\\s+', '', source) in known_people:
                target = known_people[re.sub('\\s+', '', source)]
            else:
                target = source.translate(SIMPLIFY)
                assert not re.search('[\\u3041-\\u30fa]', target), source
            script_rows.append({'member_id': event['member_id'], 'file': event['file'], 'line': event['line'], 'kind': 'nameplate', 'attribute': 'name', 'source': source, 'translation': target, 'provenance': 'Reviewed character identity or explicit role-label translation.'})
        if event['kind'] == 'SET' and attributes.get('value', '').lower() == 'scene':
            source = attributes['param']
            script_rows.append({'member_id': event['member_id'], 'file': event['file'], 'line': event['line'], 'kind': 'scene_title', 'attribute': 'param', 'source': source, 'translation': chapter_text(source, chapters), 'provenance': 'Reviewed display-only scene title; native route/key fields preserved.'})
    save_jsonl(REPORT / 'script_display_label_inventory.jsonl', script_rows)
    members = json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8'))
    metadata = next((x for x in members if x['name'] == 'scene_memory.csv'))
    source_bytes = __import__('pathlib').Path(metadata['path']).read_bytes()
    csv_rows = list(csv.reader(io.StringIO(source_bytes.decode('cp932').replace('\r\r\n', '\n'))))
    title_rows = []
    for index, row in enumerate(csv_rows[1:], 1):
        if len(row) < 2:
            continue
        title_rows.append({'member_id': metadata['id'], 'file': metadata['name'], 'row': index, 'column': 1, 'source': row[1], 'translation': chapter_text(row[1], chapters), 'provenance': 'Direct translation of display-only replay-title column; other columns preserved.'})
    save_json(REPORT / 'replay_title_translation_inventory.json', title_rows)
    words = [json.loads(line) for line in (REPORT / 'translation_wording_prepared.jsonl').read_text(encoding='utf-8').splitlines()]
    corpus = ''.join((x['translation'] for x in words + native_rows + script_rows + title_rows))
    required = sorted({ord(c) for c in corpus if not c.isspace() and c != '�'})
    (REPORT / 'final_required_characters.txt').write_text(''.join((chr(cp) for cp in required)), encoding='utf-8')
    summary = {'native_strings': len(native_rows), 'script_nameplates': sum((x['kind'] == 'nameplate' for x in script_rows)), 'script_scene_titles': sum((x['kind'] == 'scene_title' for x in script_rows)), 'replay_titles': len(title_rows), 'required_nonspace_characters': len(required), 'runtime_tested': False}
    save_json(REPORT / 'ui_translation_inventory_summary.json', summary)
    progress(f"完成{summary['native_strings']}处原生UI/姓名、{summary['script_nameplates']}条名札、{summary['script_scene_titles']}个场景标题及{summary['replay_titles']}条回想标题的翻译盘点；正文与UI并集{len(required)}个非空白码位。")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
