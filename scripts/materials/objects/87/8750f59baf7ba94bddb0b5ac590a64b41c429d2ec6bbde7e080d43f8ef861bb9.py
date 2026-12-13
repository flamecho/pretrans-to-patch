"""Classify every nonstory aligned string; propose exact extra visible fields."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_62ffe8f04c as _ptp_config
from pathlib import Path
import collections, hashlib, json, re, sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from scan_text import metadata_literals
NATIVE = _ptp_config.value('native_2f18cfc3f9')
EXTRA = _ptp_config.value('text_mapping_4c92d5c1a3')
CONTROL_CLASSES = {'Button', 'Toggle', 'Scrollbar', 'Selectable', 'MySelectableButton', 'PlayerInput', 'TMP_InputField', 'HanakareInputFiledTMP', 'MyUguiSelectableGalleryButton', 'DebugInputFiledButton', 'SelectableGestureButton', 'UguiToggleGroupIndexed', 'MyUguiToggleGroupIndexed', 'MyUguiToggleColectionIdexed', 'AdvScenarioPlayer', 'AdvSelectionManager', 'MyAdvEngine', 'HanakareInputSystem'}
RESOURCE_CLASSES = {'FontFallbackSettingsInEditor', 'FontFallbackSettingsRuntime', 'FontSettings', 'InitScene', 'NintendoFileManager', 'CameraManager', 'MyFileIOManager', 'UtageForAddressableCustomFileManager', 'AdvConfig', 'AdvScenarioThread', 'MySaveDataManager', 'AdvGalleryController', 'TitleImageMask', 'AdvVideoManager', 'MyFadeTextureStream', 'AdvGraphicManager', 'MyUtageTitle', 'AddressablesUIImageLoader', 'UtageForAddressableAdvEngineStarter', 'AdvImportScenarios', 'CustomProjectSetting', 'LanguageManager', 'MyUguiSelectableCharacter', 'MyUguiConfig', 'SpecialStageInfoView', 'ThanksPatchGalleryItem', 'ExtraGalleryDialog', 'ThanksPatchGalleryView', 'MyUguiFlowerGallery', 'MyUguiGallery', 'DicingImage', 'SpecialView', 'MySystemSaveData', 'CustomSaveData', 'MyAdvConfig', 'InputSettings', 'InputActionAsset', 'InputActionReference', 'TMP_FontAsset', 'TMP_Settings', 'TMP_StyleSheet', 'Image', 'RawImage', 'TransitionableImage', 'ImageListContainer', 'AssetBundleInfoManager', 'AssetFileManager', 'VoiceAssetDictionary', 'RandomVoiceAsset', 'SoundGroup', 'SoundManager', 'MyUguiMessageWindow', 'MyUguiBrPageIcon', 'MyUguiConfigTaggedCharacterVolume', 'MyConfigPanelInButton', 'MyConfigPanelInToggle', 'MyConfigPanelInSlider', 'TransitionableSelectionSettingData'}
KEY_CLASSES = {'UguiLocalize', 'InputGuideData', 'SelectableSystemConfigTogglePanel', 'SelectableSoundConfigTogglePanel'}

def main():
    inventory = ROOT / 'native_ui/loaded_component_inventory.json'
    rows = json.loads(inventory.read_text('utf8'))
    baseline = {(r['file'], r['pid'], r['offset']) for r in (json.loads(l) for l in (ROOT / 'ui.jsonl').read_text('utf8').splitlines())}
    candidates = []
    classification = []
    uncertain = []
    for row in rows:
        if row['cls'] in ('AdvImportBook', 'AdvChapterData'):
            continue
        for offset, text in row['strings']:
            key = (row['file'], row['pid'], offset)
            if not text:
                continue
            c = dict(file=row['file'], pid=row['pid'], offset=offset, cls=row['cls'], object=row['go'], source=text)
            if key in EXTRA:
                target, field, reason = EXTRA[key]
                c.update(category='visible_extra_or_numeric_format', suggested_target=target, field=field, evidence=reason)
                candidates.append(c.copy())
            elif key in baseline:
                c.update(category='existing_static_text_scope', evidence='Exact selector already in root ui.jsonl')
            elif row['cls'] == 'TextMeshProUGUI' and offset == 88:
                c.update(category='empty_or_missed_TMP_text', evidence='Exact TMP m_text field')
                uncertain.append(c.copy())
            elif row['cls'] == 'Text' and offset == 144:
                c.update(category='legacy_text_unclassified', evidence='Exact old UGUI m_Text field')
                uncertain.append(c.copy())
            elif row['cls'] == 'UguiListViewWithPool' and key == ('level1', 1998, 44):
                c.update(category='binary_false_positive', evidence='Raw +44 u32=1 then +48 u32=40(0x28); fields are numeric pooling configuration, no serialized string in this class. Native methods only layout/pool consumers.')
            elif row['cls'] == 'Text' and offset in (88, 108):
                c.update(category='binary_false_positive', evidence='UGUI Text true m_Text is +144; font/color/spacing bytes accidentally satisfy length UTF-8 pattern.')
            elif row['cls'] in CONTROL_CLASSES:
                c.update(category='internal_event_or_animation_identifier', evidence='Selectable transition states; Input action routes/GUIDs; UnityEvent type, method and object-argument names. Actual labels live in distinct Text/TMP components.')
            elif row['cls'] in RESOURCE_CLASSES:
                c.update(category='internal_resource_or_language_identifier', evidence='Resource/font/voice/scenario/save keys, object asset names and font locale IDs; not presented through a text component.')
            elif row['cls'] in KEY_CLASSES:
                c.update(category='existing_localization_key_scope', evidence='Preserve key; actual visible value comes from LanguageManager tables already audited by complete_ui.')
            elif row['cls'] in ('TextMeshProUGUI', 'TextMeshProNovelText', 'TextMeshProRuby', 'TransitionableText', 'TransitionableTextWithOutLine'):
                c.update(category='text_component_nontext_metadata', evidence='Actual TextMeshPro m_text is offset88 only; remaining nonempty scan candidates are pointer/scalar false positives or events.')
            else:
                c.update(category='unclassified')
                uncertain.append(c.copy())
            classification.append(c)
    meta = metadata_literals((ROOT / 'romfs_v102/Data/Managed/Metadata/global-metadata.dat').read_bytes())
    for literal, target in NATIVE.items():
        candidates.append(dict(surface='native_metadata', literal=literal, source=meta[literal], suggested_target=target, cls='DebugPrint/LanguageManagerBase', category='visible_debug_statistic', evidence='SystemUiDebugMenu.SetTextDebugInfo -> TextComponentWrapper.SetText; DebugPrint.GetDebugString and LanguageManagerBase.GetDebugString native disassembly'))
    counts = collections.Counter((c['category'] for c in classification))
    for name, data in [('screen_candidates', candidates), ('string_classification', classification), ('uncertain', uncertain)]:
        (HERE / (name + '.jsonl')).write_text(''.join((json.dumps(c, ensure_ascii=False) + '\n' for c in data)), encoding='utf8')
    report = dict(status='classified_pending_unknown_resolution' if uncertain else 'PASS_static_surface_blindspot_audit', source_inventory_sha256=hashlib.sha256(inventory.read_bytes()).hexdigest(), source_instances=len(rows), source_classes=len({r['cls'] for r in rows}), nonstory_aligned_strings_classified=len(classification), classifications=dict(counts), uncertain=len(uncertain), extra_serialized_fields=len(EXTRA), extra_serialized_translate=sum((s != next((c['source'] for c in candidates if (c.get('file'), c.get('pid'), c.get('offset')) == k)) for k, (s, _, _) in EXTRA.items())), native_statistic_label_literals=len(NATIVE), runtime_tested=False, language_identifiers='GetDebugString directly concatenates loaded language IDs from object+0x70/+0x78, language list+0x88 and defaults+0x20/+0x28. Those same IDs drive language lookup and must remain Japanese/English; localized debug labels are independently replaceable.', scope='Supplemental serialized display fields and explicit debug statistic formatters; existing scenario, localization values and gallery/title tables are not redone.')
    (HERE / 'evidence.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print('unknown', uncertain[:25])
if __name__ == '__main__':
    main()
