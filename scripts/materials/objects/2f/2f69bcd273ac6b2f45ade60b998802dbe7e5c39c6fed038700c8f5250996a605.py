"""Close actual serialized and native localization keys against shipped tables."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections, json, sys, re
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]
from build_ui import MISSING_RUNTIME

def main():
    keys = set()
    for table in json.loads((ROOT / 'native_ui/textassets.json').read_text('utf8')):
        if 197 <= table['pid'] <= 201:
            keys.update((line.split('\t')[0] for line in table['text'].lstrip('\ufeff').splitlines()[1:] if line))
    keys.update(MISSING_RUNTIME)
    components = json.loads((ROOT / 'native_ui/loaded_component_inventory.json').read_text('utf8'))
    dynamic = json.loads((ROOT / 'native_ui/dynamic_components.json').read_text('utf8'))
    required = []
    for obj in components:
        if obj['cls'] == 'UguiLocalize':
            required.extend((dict(kind='UguiLocalize', file=obj['file'], pid=obj['pid'], key=s) for p, s in obj['strings']))
    for obj in dynamic:
        if obj['cls'] == 'InputGuideData':
            required.extend((dict(kind='InputGuideData', file=obj['file'], pid=obj['pid'], key=s) for p, s in obj['strings'] if s.startswith(('Guide', 'Giode'))))
        elif obj['cls'] in ('SelectableSoundConfigTogglePanel', 'SelectableSystemConfigTogglePanel'):
            required.extend((dict(kind='toggle_config', file=obj['file'], pid=obj['pid'], key=s) for p, s in obj['strings']))
    native = json.loads((ROOT / 'native_ui/localization_literal_refs.json').read_text('utf8'))
    required.extend((dict(kind='native_literal', pc=r['pc'], owner=r['owner'], key=r['source']) for r in native if r['source']))
    required.append(dict(kind='native_constructor_default', owner='MyVideoManager.Cancel', key='MovieSkipConfirm'))
    for key, pc in (('SaveCompleted', '0x1aa75f0'), ('SaveFalied', '0x1aa7674'), ('DeleteComplate', '0x1aa8090')):
        required.append(dict(kind='native_inlined_coroutine_key', owner='MyUtageSaveLoad', file='level1', pid=2294, pc=pc, key=key))
    missing = [r for r in required if r['key'] not in keys]
    assert not missing, missing
    classification = []
    for row in native:
        if row['source']:
            continue
        owner = row['owner']
        if owner.startswith('Selectable'):
            policy = 'Actual serialized instances select configTextKey_isOn/off: On/Off, SkipForced/SkipRead, StopSelection_On/Off; every referenced key verified in target tables.'
            status = 'covered'
        elif owner.startswith('InputGuid.'):
            policy = 'Enumerates InputGuideData PID3490 entries; all Guide*/GiodeOption labels checked. Image names switch_common_* are sprite resource identifiers.'
            status = 'covered'
        elif owner.startswith('MyVideoManager.'):
            policy = 'Instance localizekey field defaults in constructor to MovieSkipConfirm; target table includes translated prompt. No serialized instance, preserved compiled prototype.'
            status = 'covered_default'
        elif owner.startswith('<OpenCompleteDialogFromCloseConfirm>'):
            policy = 'Actual MyUtageSaveLoad instance level1 PID2294. Compiler inlines coroutine initialization in WriteSaveData at0x1aa75f0/0x1aa7674 using SaveCompleted/SaveFalied, and DeleteExec at0x1aa8090 using DeleteComplate. All3 keys checked against target tables. Named wrapper has no BL callers because initialization is inlined.'
            status = 'covered_inlined_coroutine'
        elif owner.startswith('MyUguiIndexTextforKeyManual'):
            policy = 'Reads serialized localizeTextKeys list; class has zero instances in all five loaded serialized assets and all Addressable bundles (parent source audit). No on-screen consumer in this build.'
            status = 'excluded_no_loaded_instance'
        elif owner.startswith('ScreenSettingPanel'):
            policy = 'Builds ScreenMode_ + constructor FullScreen/Window; both keys translated. Zero serialized ScreenSettingPanel instances in Switch content.'
            status = 'covered_enum_no_instance'
        elif owner.startswith('MyUguiButtonManualText'):
            policy = 'ButtonKey enum string; zero serialized MyUguiButtonManualText instances. Actual manual controls use translated ExampleText physical-button entries.'
            status = 'excluded_no_loaded_instance'
        elif owner.startswith('MyUguiSwitchKeyConfigText'):
            policy = 'Enum string mapped XBox->Switch before localization; zero serialized instances in this Switch build, existing Switch key labels covered.'
            status = 'excluded_no_loaded_instance'
        elif owner.startswith('MyUguiMemoryCharacterHeader'):
            policy = 'Builds GalleryTabHeader_ + caller character key; class has zero serialized instances and method no direct native callers. Current gallery headers are other loaded classes, static component text and existing table labels.'
            status = 'excluded_no_loaded_instance'
        elif owner.startswith(('LanguageSelect.', 'LanguageSelectDialog.')):
            policy = 'Builds Language_ + LanguageManager language enum; zero serialized LanguageSelect/LanguageSelectDialog instances. Current/current/default language fixed Japanese and no visible language selector. Excluded unused prototype; language names not claimed translated.'
            status = 'excluded_no_loaded_instance'
        else:
            raise AssertionError(owner)
        classification.append(dict(**row, status=status, key_source=policy))
    assert len(classification) == 16
    absent_classes = ['MyUguiIndexTextforKeyManual', 'ScreenSettingPanel', 'MyUguiButtonManualText', 'MyUguiSwitchKeyConfigText', 'MyUguiMemoryCharacterHeader', 'LanguageSelect', 'LanguageSelectDialog', 'MyVideoManager']
    instance_counts = {cl: sum((o['cls'] == cl for o in components)) for cl in absent_classes}
    assert not any(instance_counts.values()), instance_counts
    report = dict(status='PASS', required_keys=len(required), unique_required_keys=len({r['key'] for r in required}), categories=dict(collections.Counter((r['kind'] for r in required))), missing=[], added_keys=list(MISSING_RUNTIME), required=required, dynamic_calls=classification, dynamic_unknown=0, loaded_components=len(components), prototype_instance_counts=instance_counts, excluded_prototype_policy='No class instances in loaded serialized content, checked with complete 950-bundle Addressable inventory by parent; preserved compiled unused code.', runtime_tested=False)
    (ROOT / 'native_ui/key_coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('key coverage PASS', report['required_keys'], report['unique_required_keys'], 'dynamic', len(classification), 'missing', len(missing), 'new', len(MISSING_RUNTIME))
if __name__ == '__main__':
    main()
