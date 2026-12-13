from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import csv
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
import UnityPy
import lz4.block
sys.path.insert(0, str(WORK))
import switch_source
GAME = Path(_ptp_config.value('input_554fae3cb3'))
KEYS = Path(_ptp_config.value('input_2f2062cf64'))
OUT = WORK / 'ui_translation_supplement.jsonl'
TITLE_ZH = _ptp_config.value('title_zh_f1e225b9eb')
CHAPTER_CARD_ZH = _ptp_config.value('chapter_card_zh_4f06ad54a9')
BGM_ZH = _ptp_config.value('bgm_zh_e35da36203')
ROUTE_ZH = _ptp_config.value('route_zh_726e511c09')

def add(rows: list[dict], category: str, member: str, digest: str, selector: dict, source: str, target: str) -> None:
    rows.append({'category': category, 'member': member, 'source_sha256': digest, 'selector': selector, 'source_text': source, 'translation': target, 'provenance': 'direct translation; no matching SQLite donor row'})

def main() -> None:
    mounted = switch_source.views(GAME, KEYS, hash_program=False)
    _, _, view, files, meta = mounted['update']
    rows: list[dict] = []
    counts = Counter()
    title_path = 'Data/StreamingAssets/Setting/EV_TITLE.csv'
    off, size = files[title_path]
    raw = view.read(off, size)
    title_rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
    for physical_row, row in enumerate(title_rows[1:], 1):
        if len(row) < 4 or not row[3]:
            continue
        source = row[3]
        if source not in TITLE_ZH:
            raise ValueError(f'Untranslated EV_TITLE row {physical_row}: {source!r}')
        add(rows, 'chapter_event_title', title_path, hashlib.sha256(raw).hexdigest(), {'row': physical_row, 'column': 3, 'script_id': row[2], 'title_column': 4}, source, TITLE_ZH[source])
        counts['chapter_event_title'] += 1
    bgm_path = 'Data/StreamingAssets/Setting/BGM.csv'
    off, size = files[bgm_path]
    raw = view.read(off, size)
    bgm_rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
    for physical_row, row in enumerate(bgm_rows):
        if len(row) < 2 or not row[1]:
            continue
        source = row[1]
        if source not in BGM_ZH:
            raise ValueError(f'Untranslated BGM row {physical_row}: {source!r}')
        add(rows, 'music_room_title', bgm_path, hashlib.sha256(raw).hexdigest(), {'row': physical_row, 'column': 1, 'id': row[0]}, source, BGM_ZH[source])
        counts['music_room_title'] += 1
    inventory = WORK / 'ui_addressables_inventory.jsonl'
    for line in inventory.read_text(encoding='utf-8').splitlines():
        item = json.loads(line)
        if item['field'] != 'm_text':
            continue
        source = item['text']
        if source not in CHAPTER_CARD_ZH:
            raise ValueError(f'Untranslated chapter-card text: {source!r}')
        bundle_path = item['bundle']
        bundle_offset, bundle_size = files[bundle_path]
        bundle_raw = view.read(bundle_offset, bundle_size)
        add(rows, 'chapter_card', bundle_path, hashlib.sha256(bundle_raw).hexdigest(), {'path_id': item['path_id'], 'field': item['field'], 'asset_name': item['asset_name']}, source, CHAPTER_CARD_ZH[source])
        counts['chapter_card'] += 1
    text_assets = [('Data/sharedassets16.assets', 'ChartDataBase', 1), ('Data/sharedassets6.assets', 'SelectDataBase', 1), ('Data/sharedassets7.assets', 'CgDataBase', 3)]
    for member, asset_name, display_column in text_assets:
        off, size = files[member]
        raw = view.read(off, size)
        env = UnityPy.load(io.BytesIO(raw))
        obj = next((o for o in env.objects if o.type.name == 'TextAsset' and o.peek_name() == asset_name))
        script = obj.read().m_Script
        table = list(csv.reader(io.StringIO(script, newline='')))
        for physical_row, row in enumerate(table):
            if physical_row == 0 and member.endswith('sharedassets16.assets'):
                continue
            if len(row) <= display_column or not row[display_column]:
                continue
            source = row[display_column]
            if source not in ROUTE_ZH:
                raise ValueError(f'Untranslated {asset_name} row {physical_row}: {source!r}')
            add(rows, 'gallery_route_label', member, hashlib.sha256(raw).hexdigest(), {'path_id': obj.path_id, 'asset_name': asset_name, 'row': physical_row, 'column': display_column}, source, ROUTE_ZH[source])
            counts[f'gallery_route_label:{asset_name}'] += 1
    with OUT.open('w', encoding='utf-8', newline='\n') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
    report = {'schema': 'pretrans-ui-translation-supplement-v1', 'update_ivfc_root': meta.get('ivfc_root'), 'counts': dict(counts), 'records': len(rows), 'unique_chapter_titles': len({r['source_text'] for r in rows if r['category'] == 'chapter_event_title'}), 'output': str(OUT)}
    report_path = WORK / 'ui_translation_supplement_report.json'
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
