"""Actual sideA serialized/native language key closure and prototype evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections, json, sys
P = Path(__file__).resolve().parent
sys.path[:0] = [str(P), str(P.parent)]
from build_ui import MISSING_RUNTIME

def main():
    inventory = json.loads((P / 'loaded_component_inventory.json').read_text('utf8'))
    keys = set(MISSING_RUNTIME)
    for t in json.loads((P / 'language_tables_inventory.json').read_text('utf8')):
        keys.update((row['key'] for row in t['values']))
    serialized = json.loads((P / 'serialized_key_audit.json').read_text('utf8'))
    required = [dict(kind='serialized', **r) for r in serialized['references']]
    calls = json.loads((P / 'native_localize_calls.json').read_text('utf8'))
    traces = json.loads((P / 'native_all_game_trace.json').read_text('utf8'))
    byid = {r['method']['id']: r for r in traces}
    types = json.loads((P / 'metadata_types.json').read_text('utf8'))
    enum = {name: [f['name'] for f in next((t for t in types if t['name'] == name))['fields']][1:] for name in ('SystemText', 'ErrorMsg')}
    classifications = []
    for call in calls:
        owner = call['owner']
        target = call['target'][0]
        key = call['source']
        if owner.startswith(('LanguageManagerBase.', 'AdvCharacterInfo.')):
            continue
        record = dict(**call)
        if target == 'LanguageErrorMsg.LocalizeTextFormat':
            n = call['arg0'][1]
            assert call['arg0'][0] == 'int'
            key = enum['ErrorMsg'][n]
            assert key in keys, key
            required.append(dict(kind='native_enum', key=key, owner=owner, pc=call['pc']))
            record.update(status='covered_enum', keys=[key])
        elif target == 'LanguageSystemText.LocalizeText':
            n = call['arg0'][1]
            assert call['arg0'][0] == 'int'
            key = enum['SystemText'][n]
            required.append(dict(kind='native_enum', key=key, owner=owner, pc=call['pc']))
            record.update(status='covered_enum', keys=[key])
        elif target == 'LanguageManagerBase.LocalizeText' and key is not None:
            if key in ('SystemText', 'ChapterText', 'Localize'):
                if key == 'ChapterText':
                    record.update(status='covered_table_column', policy='ScenarioLabel lookup in actual ChapterText172 source rows; target values translated; labels remain unchanged.')
                elif key == 'Localize':
                    extra = next((g for g in json.loads((P / 'chapter_parsed.json').read_text('utf8'))['grids'] if Path(g['name']).name == 'Extra.csv'))
                    assert len(extra['rows']) == 1
                    record.update(status='excluded_no_data', policy='Loaded Flower item template but Extra.csv has header only; dynamic NameText has zero data candidates.')
                elif owner.startswith('MyUguiFlowerGalleryItem'):
                    actual = call['arg2']
                    assert actual and actual[0] == 'literal'
                    value = next((r['source'] for r in json.loads((P / 'metadata_literals.json').read_text('utf8')) if r['id'] == actual[1]))
                    required.append(dict(kind='native_table_key', key=value, owner=owner, pc=call['pc']))
                    record.update(status='covered_table_key', keys=[value])
                else:
                    assert owner in ('TitleSelectObject.OnSelect', '<InitTask>d__7.MoveNext'), owner
                    assert not any((r['cls'] == 'TitleSelectObject' for r in inventory))
                    record.update(status='excluded_no_loaded_instance', policy='TitleSelectObject absent in all2222 components and Addressables491 bundle inventory. Native constructor default TitleTips_Start belongs to unused selector prototype.')
            else:
                required.append(dict(kind='native_literal', key=key, owner=owner, pc=call['pc']))
                record.update(status='covered_literal', keys=[key])
        elif owner.startswith(('SelectableSoundConfigTogglePanel.', 'SelectableSystemConfigTogglePanel.')):
            values = [s['value'] for r in inventory if r['cls'] == owner.split('.')[0] for s in r['strings']]
            record.update(status='covered_serialized_dynamic', keys=sorted(set(values)))
        elif owner.startswith('InputGuid.'):
            record.update(status='covered_serialized_dynamic', policy='Actual level1 PID1211 references InputGuideData3143; native reads entry+0x18 localization key. All Guide*/Giode* source values included in serialized required set.')
        elif owner.startswith('MyVideoManager.'):
            value = 'MovieSkipConfirm'
            required.append(dict(kind='native_constructor_default', key=value, owner=owner))
            record.update(status='covered_constructor_default', keys=[value], policy='Constructor0x1770700 literal3548 ->localizekey+0x48; translated even though no loaded MyVideoManager instance.')
        elif owner.startswith('<OpenCompleteDialogFromCloseConfirm>'):
            vals = ['SaveCompleted', 'SaveFalied', 'DeleteComplate']
            required.extend((dict(kind='native_inlined_coroutine', key=k, owner=owner) for k in vals))
            record.update(status='covered_inlined_coroutine', keys=vals, policy='Actual MyUtageSaveLoad level1 PID1643; compiler inlines initialization in save0x177b414/0x177b4a4 and delete0x177bf84. Missing named-wrapper BL does not imply inactive.')
        elif owner.startswith('MyUtageMainGame.OnTapEnd'):
            vals = ['EndSceneConfirm', 'EndOmakeConfirm', 'EndChapterConfirm']
            required.extend((dict(kind='native_conditional_key', key=k, owner=owner) for k in vals))
            record.update(status='covered_conditional_keys', keys=vals, policy='Native csel chooses3 literal keys based on active gallery mode.')
        else:
            class_name = owner.split('.')[0]
            absent = ('MyUguiIndexTextforKeyManual', 'ScreenSettingPanel', 'MyUguiButtonManualText', 'MyUguiSwitchKeyConfigText', 'MyUguiMemoryCharacterHeader', 'LanguageSelect', 'LanguageSelectDialog', 'MessagePreview')
            assert class_name in absent, call
            assert not any((r['cls'] == class_name for r in inventory)), class_name
            record.update(status='excluded_no_loaded_instance', policy='Class absent in complete2222-component inventory and491 Addressable bundles; serialized key source does not exist in loaded build.')
            if class_name == 'ScreenSettingPanel':
                record['known_constructor_keys'] = ['ScreenMode_FullScreen', 'ScreenMode_Window']
            if class_name == 'MessagePreview':
                record['known_constructor_key'] = 'SampleMessageSpeed'
                record['fallback_literal_translated'] = 8860
        classifications.append(record)
    missing = [r for r in required if r['key'] not in keys]
    assert not missing, missing
    report = dict(status='PASS', scope='All serialized UguiLocalize/InputGuideData/toggle values and all direct native LocalizeText sites in mapped Assembly-CSharp methods.', required_references=len(required), unique_keys=len({r['key'] for r in required}), missing=[], unknown_dynamic=0, added_SystemText_keys=list(MISSING_RUNTIME), required=required, native_calls=classifications, runtime_tested=False)
    (P / 'key_coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(report['status'], 'required', report['required_references'], 'unique', report['unique_keys'], 'new', len(MISSING_RUNTIME), 'classified calls', len(classifications))
if __name__ == '__main__':
    main()
