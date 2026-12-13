"""Translate typed UI fields without changing asset IDs or script identities."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a7e7690570 as _ptp_config
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import re
import sqlite3
from extract_and_match import decode, normalized, attrs
from ui_supplement import EXTRA
WORK = Path(__file__).resolve().parent
SRC = WORK / 'native_extract'
OUT = WORK / 'translated_native'
LITERAL = re.compile('"(?:\\\\.|[^"\\\\])*"|\\\'(?:\\\\.|[^\\\'\\\\])*\\\'')
NAMES = _ptp_config.value('names_248b74f77f')
PLACES = _ptp_config.value('places_efbc7dcb20')
NPC = _ptp_config.value('npc_f434113e5d')
TJS = {'InfoMessageWindow.tjs': _ptp_config.value('text_mapping_282b4491f3'), 'InputNamePanel.tjs': _ptp_config.value('text_mapping_f82fcd6f01'), 'SystemDataManager.tjs': {x: NAMES[x] for x in ('アリス', 'リデル')}, 'SystemDefineOriginal.tjs': {**NAMES, **PLACES, '昼': '白天', '夕': '傍晚', '夜': '夜晚'}, 'ShortScenario.tjs': PLACES, 'OriginalTagAssistant.tjs': {x: NAMES[x] for x in ('アリス', 'リデル')}, 'KAGWindowEx.tjs': _ptp_config.value('text_mapping_78e8161949'), 'MainWindow.tjs': _ptp_config.value('text_mapping_8d4d6f126b'), 'SaveDataPanel.tjs': _ptp_config.value('text_mapping_47e71cddb1'), 'SaveLoadPanel.tjs': _ptp_config.value('text_mapping_5eda895b37'), 'MessWinButtonPlugin.tjs': _ptp_config.value('text_mapping_7f2b1ce345'), 'UISceneCharacterSelect.tjs': _ptp_config.value('text_mapping_551f940b08'), 'UISceneExplanation.tjs': _ptp_config.value('text_mapping_3767fc6f5d'), 'YesNoDialog.tjs': _ptp_config.value('text_mapping_110141b50c'), 'YesNoDialogEx.tjs': _ptp_config.value('text_mapping_ba19e5db9f'), 'Config.tjs': _ptp_config.value('text_mapping_730010ed6c'), 'Utils.tjs': _ptp_config.value('text_mapping_153a4290bf')}
MENUS = _ptp_config.value('menus_8636becfa1')
TJS['Menus.tjs'] = MENUS
for _name, _mapping in EXTRA.items():
    TJS.setdefault(_name, {}).update(_mapping)
CSV_MESSAGES = _ptp_config.value('csv_messages_3bd31f8128')
TITLE_PARTS = _ptp_config.value('title_parts_31e87bef01')

def unescape(text):
    return re.sub('\\\\([\\\\\\"\'nrt])', lambda m: {'n': '\n', 'r': '\r', 't': '\t'}.get(m[1], m[1]), text)

def escaped(text, quote):
    return text.replace('\\', '\\\\').replace(quote, '\\' + quote).replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')

def encode_like(original, text):
    if original.startswith((b'\xff\xfe', b'\xfe\xff')):
        return text.encode('utf-16')
    try:
        return text.encode('cp932')
    except UnicodeEncodeError:
        return text.encode('utf-16')

class Translator:

    def __init__(self):
        self.donor = defaultdict(set)
        with sqlite3.connect(WORK / 'donor.sqlite') as con:
            for row_id, source, value in con.execute('SELECT id,source,machineTrans FROM artificialtrans'):
                target = json.loads(value or '{}').get('rengong')
                if target:
                    self.donor[normalized(source)].add((row_id, target))
        self.ledger = []

    def selected(self, source, target, context, method='current_model_direct_translation'):
        candidates = sorted(self.donor.get(normalized(source), set()))
        matching = [item for item in candidates if item[1] == target]
        if matching:
            method = 'provided_sqlite.rengong_exact_context_confirmed'
        self.ledger.append({'source': source, 'translation': target, 'context': context, 'provenance': method, 'donor_exact_candidates': [{'id': i, 'translation': t} for i, t in candidates], 'translation_api_called': False})
        return target

def title_translate(text):
    replacements = {**NAMES, **TITLE_PARTS}
    pattern = re.compile('|'.join((re.escape(s) for s in sorted(replacements, key=len, reverse=True))))
    result = pattern.sub(lambda m: replacements[m.group()], text)
    result = result.translate(str.maketrans('０１２３４５６７８９', '0123456789'))
    assert not re.search('[\u3040-ヿ･-ﾟ]', result), (text, result)
    return result

def main():
    OUT.mkdir(exist_ok=True)
    translator = Translator()
    replacements = []
    choice_rows = [json.loads(s) for s in (WORK / 'text_audit/scenario_wording_frozen.jsonl').read_text(encoding='utf-8').splitlines()]
    choice_index = defaultdict(set)
    for row in choice_rows:
        if row['kind'] == 'choice':
            choice_index[row['source']].add(row['target_wording'])

    def choice_identity(value, context):
        parts = value.split('|')
        available = choice_index.get(parts[0], set())
        if not available:
            selected = []
            for row in choice_rows:
                if row['kind'] != 'choice':
                    continue
                if row['source'].rstrip('。') != parts[0].rstrip('。'):
                    continue
                control = attrs(row['control'])
                if len(parts) == 3 and (control.get('file') != parts[1] or control.get('target') != parts[2]):
                    continue
                selected.append(row)
            available = {row['target_wording'] for row in selected}
        if len(available) == 1:
            parts[0] = translator.selected(parts[0], next(iter(available)), context, 'same_display_choice_translation_with_branch_identity_retained')
        elif re.search('[\u3040-ヿ]', parts[0]):
            raise AssertionError(('Unresolved replay choice identity', context, value, available))
        return '|'.join(parts)
    for name, mapping in TJS.items():
        path = SRC / 'system_tjs' / name
        original = path.read_bytes()
        text = decode(original)
        changed_count = [0]

        def replace_literal(match):
            quote = match.group()[0]
            source = unescape(match.group()[1:-1])
            target = mapping.get(source)
            if target is None:
                return match.group()
            target = translator.selected(source, target, f'system.cpk/{name}:literal@{match.start()}')
            changed_count[0] += source != target
            return quote + escaped(target, quote) + quote
        revised = LITERAL.sub(replace_literal, text)
        if name == 'MainWindow.tjs':
            before = 'var prompt="「"+historyOfStore[0].core.currentPageName+"」吗？"'
            after = 'var prompt="是否返回「"+historyOfStore[0].core.currentPageName+"」？"'
            assert revised.count(before) == 1
            revised = revised.replace(before, after, 1)
            translator.selected('「<chapter>」まで戻りますか?', '是否返回「<chapter>」？', 'MainWindow.tjs:guarded history prompt expression')
        if name == 'InputNamePanel.tjs':
            for before, after in [('var textL=["ア","リ","ス"]', 'var textL=["爱","丽","丝"]'), ('var textR=["リ","デ","ル"]', 'var textR=["利","德","尔"]')]:
                assert revised.count(before) == 1
                revised = revised.replace(before, after, 1)
                translator.selected(before, after, 'InputNamePanel.tjs:default keyboard reset character arrays')
        if revised != text:
            target = OUT / 'system.cpk' / name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(encode_like(original, revised))
            replacements.append({'archive': 'system.cpk', 'member': name, 'path': str(target), 'literal_updates': changed_count[0]})
    path = SRC / 'system_tjs/defineFileNames.tjs'
    original = path.read_bytes()
    text = decode(original)

    def forced_literal(match):
        value = unescape(match.group()[1:-1])
        if '|' in value and re.search('\\|[^|]+\\.ks\\|\\*', value):
            result = choice_identity(value, f'defineFileNames.tjs:replay condition@{match.start()}')
            return match.group()[0] + escaped(result, match.group()[0]) + match.group()[0]
        return match.group()
    revised = LITERAL.sub(forced_literal, text)
    if revised != text:
        target = OUT / 'system.cpk/defineFileNames.tjs'
        target.write_bytes(encode_like(original, revised))
        replacements.append({'archive': 'system.cpk', 'member': path.name, 'path': str(target)})
    original_csv = SRC / 'system_resources/system_resident'
    for path in original_csv.glob('*.csv'):
        raw = path.read_bytes()
        text = decode(raw)
        result = []
        changed = False
        for row_number, line in enumerate(text.splitlines(keepends=True)):
            match = re.fullmatch('(.*?)(\\r\\n|\\r|\\n|$)', line, re.S)
            body, ending = (match[1], match[2])
            cells = body.split(',')
            if row_number:
                indices = []
                if path.name == 'ks_name.csv':
                    indices = [2]
                elif path.name == 'relatename_image.csv':
                    indices = [1]
                elif path.name == 'messagedata.csv':
                    indices = [5]
                elif path.name == 'modeselmessagedata.csv':
                    indices = [2]
                elif path.name.startswith('memory_'):
                    indices = [9]
                for column in indices:
                    if column >= len(cells) or not cells[column]:
                        continue
                    source = cells[column]
                    if path.name == 'ks_name.csv':
                        target = title_translate(source)
                    elif path.name == 'relatename_image.csv':
                        target = {**NAMES, **NPC}[source]
                    elif path.name.startswith('memory_'):
                        target = choice_identity(source, f'{path.name}:row{row_number}:forced choice')
                    else:
                        target = CSV_MESSAGES[source]
                    assert ',' not in target and '\n' not in target and ('\r' not in target)
                    if target != source:
                        cells[column] = translator.selected(source, target, f'system_resident.cpk/{path.name}:row{row_number}:column{column}')
                        changed = True
            result.append(','.join(cells) + ending)
        if changed:
            target = OUT / 'system_resident.cpk' / path.name
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(encode_like(raw, ''.join(result)))
            replacements.append({'archive': 'system_resident.cpk', 'member': path.name, 'path': str(target)})
    ledger = WORK / 'text_audit/ui_translations.jsonl'
    path = SRC / 'system_resources/system/about.ks'
    raw = path.read_bytes()
    original_about = decode(raw)
    revised_about = original_about.replace(_ptp_config.value('original_text_97f60fa616'), _ptp_config.value('replacement_text_c3acc29524'), 1).replace(_ptp_config.value('original_text_f586576f68'), _ptp_config.value('replacement_text_aa36fec8d2'), 1)
    assert revised_about != original_about
    target = OUT / 'system.cpk/about.ks'
    target.write_bytes(encode_like(raw, revised_about))
    replacements.append({'archive': 'system.cpk', 'member': 'about.ks', 'path': str(target)})
    translator.selected('バージョン情報', '版本信息', 'system.cpk/about.ks:title')
    translator.selected('更新日', '更新日期', 'system.cpk/about.ks:visible body outside message macro')
    ledger.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in translator.ledger)), encoding='utf-8')
    manifest = {'replacements': replacements, 'translated_ui_fields': len(translator.ledger), 'provenance_ledger': str(ledger), 'all_other_resource_members_preserved': True, 'image_text_translated': False, 'runtime_tested': False}
    (WORK / 'text_audit/ui_replacements.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print({'changed_native_members': len(replacements), 'translated_ui_fields': len(translator.ledger)})
if __name__ == '__main__':
    main()
