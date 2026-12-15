"""Pre-approval census only: audit text carriers and conservative DB matches."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
import sys
import unicodedata
import UnityPy
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parents[1]
SKILLS = Path(_ptp_config.value('input_284781f77c'))
sys.path.insert(0, str(SKILLS / 'vn-custom-bytecode-text/scripts'))
sys.path.insert(0, str(WORK / 'scripts'))
from kamigami_scr_extract import boxes
from inspect_baseline import progress
CORRECTIONS = _ptp_config.value('corrections_3fdeefaa03')

def normalized(text):
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', text))

def scripts(path):
    environment = UnityPy.load(str(path))
    result = {}
    for obj in environment.objects:
        if obj.type.name == 'TextAsset':
            tree = obj.read()
            if tree.m_Name in result:
                raise ValueError('Duplicate script name')
            result[tree.m_Name] = tree.m_Script.encode('utf-8', 'surrogateescape').decode('utf-8-sig')
    return result

def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for child in value:
            yield from strings(child)
    elif isinstance(value, dict):
        for child in value.values():
            yield from strings(child)

def main():
    dbpath = next((WORK / 'database').glob('*.sqlite'))
    exact, norm = ({}, {})
    dbchars = set()
    corrections = []
    with sqlite3.connect(dbpath.as_uri() + '?mode=ro', uri=True) as db:
        for row_id, source, translation, origin in db.execute('select id,source,machineTrans,origin from artificialtrans'):
            target = json.loads(translation or '{}').get('rengong')
            if not isinstance(target, str) or not target.strip():
                continue
            if row_id in CORRECTIONS:
                before, after, reason = CORRECTIONS[row_id]
                assert target == before
                corrections.append({'database_row': row_id, 'source': source, 'before': before, 'after': after, 'reason': reason, 'status': 'recorded_for_next_build_not_yet_packaged', 'scope': 'translation_correction_before_layout_freeze'})
                target = after
            dbchars.update(target)
            for key in {source, origin} - {None, ''}:
                exact.setdefault(key, set()).add(target)
                norm.setdefault(normalized(key), set()).add(target)
    with (WORK / 'reports/translation_corrections.jsonl').open('w', encoding='utf-8') as output:
        for row in corrections:
            output.write(json.dumps(row, ensure_ascii=False) + '\n')
    totals = Counter()
    per_script, unresolved, kana = ([], [], [])
    current_chars = set()
    old_typos = Counter()
    for bundle in ('scenario00', 'scenario01'):
        relative = f'Data/StreamingAssets/scenario/{bundle}'
        original, baseline = (scripts(WORK / 'original' / relative), scripts(WORK / 'baseline' / relative))
        assert set(original) == set(baseline)
        for name in sorted(original):
            source_boxes, target_boxes = (boxes(original[name]), boxes(baseline[name]))
            totals['scripts'] += 1
            totals['source_pages_and_choices'] += len(source_boxes)
            totals['current_pages_and_choices'] += len(target_boxes)
            if len(source_boxes) != len(target_boxes):
                totals['page_count_mismatch_scripts'] += 1
            for slot, source in enumerate(source_boxes):
                choices = exact.get(source)
                kind = 'exact'
                if not choices:
                    choices = norm.get(normalized(source))
                    kind = 'normalized'
                if not choices:
                    totals['db_unmatched'] += 1
                    unresolved.append({'bundle': bundle, 'script': name, 'slot': slot, 'source': source, 'reason': 'missing'})
                elif len(choices) != 1:
                    totals['db_ambiguous'] += 1
                    unresolved.append({'bundle': bundle, 'script': name, 'slot': slot, 'source': source, 'reason': 'ambiguous', 'candidates': sorted(choices)})
                else:
                    totals[f'db_{kind}'] += 1
            for slot, target in enumerate(target_boxes):
                current_chars.update(target)
                if re.search('[ぁ-ゖァ-ヺ]', target):
                    kana.append({'bundle': bundle, 'script': name, 'slot': slot, 'text': target})
            for ch in '禈﹣':
                old_typos[ch] += sum((text.count(ch) for text in target_boxes))
            per_script.append({'bundle': bundle, 'script': name, 'source_pages_and_choices': len(source_boxes), 'current_pages_and_choices': len(target_boxes)})
        progress(f'已核查{bundle}脚本身份及页数、保守译库匹配，未写回游戏资源。')
    donors = {}
    for relative in ('Data/StreamingAssets/scene/scene', 'Data/StreamingAssets/scene/scene_fd', 'Data/StreamingAssets/ui/uiobj00'):
        environment = UnityPy.load(str(WORK / 'original' / relative))
        for obj in environment.objects:
            if obj.type.name == 'MonoBehaviour' and obj.serialized_type.nodes:
                donors[obj.serialized_type.script_id.hex()] = obj.serialized_type.nodes
    widget_rows, json_assets = ([], [])
    for relative in ('Data/data.unity3d', 'Data/StreamingAssets/scene/scene', 'Data/StreamingAssets/scene/scene_fd', 'Data/StreamingAssets/ui/uiobj00'):
        environment = UnityPy.load(str(WORK / 'baseline' / relative))
        for obj in environment.objects:
            if obj.type.name == 'TextAsset':
                asset = obj.read()
                try:
                    parsed = json.loads(asset.m_Script)
                except (ValueError, TypeError):
                    continue
                values = list(strings(parsed))
                current_chars.update(''.join(values))
                json_assets.append({'bundle': relative, 'file': obj.assets_file.name, 'id': obj.path_id, 'name': asset.m_Name, 'strings': len(values)})
            elif obj.type.name == 'MonoBehaviour':
                try:
                    tree = obj.read_typetree(nodes=donors.get(obj.serialized_type.script_id.hex()), check_read=False)
                except Exception:
                    continue
                for field in ('m_Text', 'm_text', 'text', 'pageTitle', 'initname', 'initnickname', 'playerdefaultname'):
                    text = tree.get(field)
                    if isinstance(text, str) and text:
                        current_chars.update(text)
                        widget_rows.append({'bundle': relative, 'file': obj.assets_file.name, 'id': obj.path_id, 'field': field, 'text': text})
    font_path = next((WORK.parent / 'resources/fonts/Kamigami_NS_candidates_20261205/LxgwMarkerGothic/release').glob('*/fonts/ttf/*.ttf'))
    with TTFont(font_path) as font:
        cmap = font.getBestCmap()
    missing = lambda chars: sorted((ch for ch in chars if ord(ch) >= 32 and (not ch.isspace()) and (ord(ch) not in cmap or cmap[ord(ch)] == '.notdef')))
    report = {'counts': dict(totals), 'current_scenario_kana_records': len(kana), 'old_typo_occurrences': dict(old_typos), 'db_missing_glyphs_after_recorded_corrections': missing(dbchars), 'current_visible_and_json_superset_missing_glyphs': missing(current_chars), 'current_visible_and_json_superset_characters': len(current_chars), 'widgets': len(widget_rows), 'json_assets': len(json_assets), 'caveats': ['JSON superset includes internal identifiers and non-visible data; missing symbols need semantic triage.', 'Kana is a triage list, not automatically an untranslated string.', 'No translation edits or soft wrapping have been written to runtime resources.']}
    for name, value in (('text_preflight.json', report), ('scenario_inventory.json', per_script), ('unmatched_db.json', unresolved), ('scenario_kana_triage.json', kana), ('current_widget_texts.json', widget_rows), ('current_json_assets.json', json_assets)):
        (WORK / 'reports' / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    progress('全文预检已保存：缺字、译库未命中、现补丁假名、界面文字及JSON资源均已列清单。字体确认前不制作正式补丁。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
