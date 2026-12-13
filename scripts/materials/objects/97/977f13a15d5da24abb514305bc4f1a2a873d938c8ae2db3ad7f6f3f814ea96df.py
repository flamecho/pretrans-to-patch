raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections, hashlib, json, re, struct, sys
P = Path(__file__).resolve().parent
sys.path[:0] = [str(P), str(P.parent)]
from source_inventory import ROOT
from build_ui import NATIVE, formats, styles, metadata_bytes

def write(name, x):
    (P / name).write_text(json.dumps(x, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def main():
    trace = json.loads((P / 'native_all_game_trace.json').read_text('utf8'))
    instances = json.loads((P / 'loaded_component_inventory.json').read_text('utf8'))
    loaded = {r['cls'] for r in instances}
    methods = [r for r in trace if r['method']['module'] == 'Assembly-CSharp.dll' and r['method']['type'] in loaded]
    refs = [dict(owner=r['method']['type'] + '.' + r['method']['name'], **s) for r in methods for s in r['literals']]
    categories = {}
    for item in refs:
        categories.setdefault(item['source'], []).append(item)
    keyset = {r['key'] for r in json.loads((P / 'key_coverage.json').read_text('utf8'))['required']}
    named_debug = {'Tab index {0}is out of range', 'volumeTag is Empty!', 'waitHandles', 'w: ', 'Omake解放：', 'Omakeシナリオ解放：', '解放済み', 'シナリオ解放：', 'CGスチル解放：', 'Voice Play Unlocked!', 'Jump OmakeScenario.', 'Voice Play Locked.', ' is not support ', 'graphic is null', 'Not Found AssetFile :', 'index < CHARACTERS.Length', 'device chenged : ', 'SaveData is Disabled', 'Failed to open preselected user.'}
    pure_formats = {'{0}', '{0,2}/{1,2}', '----/--/-- --:--', 'yyyy/MM/dd HH:mm', '【', '】', '.'}
    labels = []
    for source, rows in categories.items():
        ids = sorted({r['literal'] for r in rows})
        owners = sorted({r['owner'] for r in rows})
        if any((i in NATIVE for i in ids)):
            policy = 'translated_native_visible_or_default'
            note = 'Default initializer or confirmed displayed TMP debug label; see native_default_slots/debug evidence.'
        elif source in keyset or source in ('SystemText', 'ChapterText', 'Localize', 'OmakeListIndexText'):
            policy = 'preserved_localization_key'
            note = 'Keep lookup identifier; translated data value checked in key_coverage.'
        elif source in pure_formats:
            policy = 'preserved_numeric_format_or_punctuation'
            note = 'No linguistic text; retain placeholders/date syntax and punctuation.'
        elif source in named_debug:
            policy = 'preserved_diagnostic_log'
            note = 'Actual native consumer calls Debug.Log/Debug.LogError or assert; diagnostics excluded from normal display labels.'
        elif source in ('Control', 'Ctrl'):
            policy = 'preserved_physical_button_name'
            note = 'HanakareInputSystem.GetDisplayString replaces full Control key name with standard Ctrl. Physical keyboard key identity retained.'
        else:
            policy = 'preserved_internal_resource_parameter_event'
            note = 'Actual consumer uses resource path, Animator state/property, command dispatch, parameter/save key, language identifier or sound category; no literal set_text consumer.'
        labels.append(dict(source=source, literals=ids, owners=owners, classification=policy, reason=note, refs=rows))
    write('loaded_native_literal_classification.json', labels)
    write('loaded_native_literal_refs.json', refs)
    evidence = dict(status='PASS_static_native_display_inventory', loaded_component_classes=len(loaded), loaded_CSharp_classes=len({r['method']['type'] for r in methods}), loaded_CSharp_methods=len(methods), literal_references=len(refs), unique_literals=len(labels), scanned_CSharp_methods=sum((r['method']['module'] == 'Assembly-CSharp.dll' for r in trace)), classifications=dict(collections.Counter((r['classification'] for r in labels))), unknown=0, runtime_tested=False, boundary_policy='All mapped methods use next mapped native method boundary. Sole sparse final ComputeStringHash method stops at proven return after all forward branches, avoiding attributing later unregistered code/literals to it.', provenance='Actual metadata31 native pointers; UnityEngine.CoreModule pointers independently mapped for precise Debug.Log/LogError distinction.', files=['native_method_map.json', 'native_all_game_trace.json', 'loaded_native_literal_refs.json', 'loaded_native_literal_classification.json', 'debug_consumer_evidence.json'])
    write('native_surface_coverage.json', evidence)
    ledger = [json.loads(s) for s in (P / 'ui_ledger.jsonl').read_text('utf8').splitlines()]
    for row in ledger:
        assert formats(row['source']) == formats(row['target']) or row.get('added'), row
        assert styles(row['source']) == styles(row['target']), row
    metadata, report = metadata_bytes()
    (P / 'candidate_global-metadata.dat').write_bytes(metadata)
    saved_path = P / 'ui_saved_readback_verification.json'
    saved = json.loads(saved_path.read_text('utf8'))
    assert saved['status'] == 'PASS' and saved['saved_and_reopened'], saved
    assert saved['all_grid_utf16_lengths'] and saved['chapter_exact_eof'], saved
    assert saved['source_files_unchanged'], saved
    assert sum(saved['checked'].values()) == len(ledger) - sum((r['surface'] == 'speaker_literal' for r in ledger)), saved
    saved_evidence = dict(report=saved_path.name, status=saved['status'], saved_and_reopened=saved['saved_and_reopened'], checked=saved['checked'], unchanged_non_target_objects=saved['unchanged_non_target_objects'], all_grid_utf16_lengths=saved['all_grid_utf16_lengths'], chapter_exact_eof=saved['chapter_exact_eof'], source_files_unchanged=saved['source_files_unchanged'], runtime_tested=saved['runtime_tested'], scope='UI-only env.file.save() then UnityPy.load(saved bytes); story speaker_literal targets are applied by parent. Parent must repeat verify_ui on the final saved/reopened merged resources.')
    native = dict(status='UI_targets_frozen', source=dict(metadata_version=31, unity='2022.3.45f1', native_modules='native_modules.json'), language=dict(component='sharedassets1.assets PID3144', default_data_current_voice='Japanese', serialized_refs=[183, 184, 182, 185, 186], text_mode=1, native='AdvCommandText iterator0x33f3460 uses Text enum27 and AdvParser0x34049c0; LanguageManagerBase0x34bbaf0 mode1 ->ByNoSwap0x34bbd70 ->GetLocalizedColumnName0x34bbf00 chooses current Japanese column.', policy='Patch Text+Japanese; retain all English cells including27 Input differences.', evidence='language_consumer_evidence.json'), default_name=dict(constructor='InputName..ctor0x17155d0: literal8901雛 to+0x90 and8875original family to+0x98.', init='InputName.Init0x17149e0: defaultName_6455/defaultFamilyName_6454 + CurrentLanguage; AdvParamManager then writes first/family TMP.', reset='SetDefaultInput0x1714d10; OnResetInputField0x17150b0; ResetInputField0x1715100; ResetExec0x1713dc0 use+0x90/+0x98.', settings_reset='InputNameInConfig.ResetExecConfig0x1717750 resets then calls SaveFamilyName0x1717520 and SaveFirstName0x1717610. Existing saves not edited by patch.', dynamic='MyAdvEngine.OnBeginScenarioAfterParameterInitialized0x1773210 TrySetParameter(name/familyName) from custom saved values. IsDefaultNameParam0x1773590 compares name against defaultName_Japanese Param; lowercase macro keys preserved.', nameplate='AdvCharacterInfo.Create0x3408b60 looks up CharacterName; unmatched literal path0x3408f2c stores originalArg1 atNameText+0x18. Getter0x34095f0 runs TextData.MakeLogText0x352cff0 then LocalizeText. No HIN or雛 CharacterName key in sideA.', protected='7814<param=name> and401<param=empty_name> speakers untouched; exact103 literal speaker map exported separately.', limit='Actual InputName level1 PID1678 refs TMP_InputFields1639/1681; shared template3716 refs4092/3761. All4 serializedm_CharacterLimit5@424. TMP getter0x30ad840 runtime+0x1ac confirms field. Separate native first/family checks Shift_JIS4371 with10B limit fromTextChecker.cctor0x171d0e0.', files=['default_name_disassembly.json', 'native_default_slots.json', 'input_fields_raw.json', 'selected_consumer_evidence.json', 'speaker_key_audit.json']), chapter=dict(pid=2768, grids=13, exact_eof=True, tail_bytes=0, text_length='Every cell UTF16 sum; actual StringGrid.AddRow0x3524da0/0x3525160 accumulatesstring.Length into+0x2c. All13source sums match, target sums recomputed.', display='3258NameText/106 unique;172gallery Title andJapanese paired values;11countdownvoiceTitle/Japanese;279music rows with emptyTitle retained.', style='All344gallery displaycells preserve exact ordered rich control tags/parameters;32titles containcontrols.', video='5Categollyその他 unchanged as filter keys; nativeAdvVideoSetting.CreateGalleryDataList readsCategory+0x38 for filtering, currentMyUguiMemoryGallery movie branch passes emptyfilter and count not label.', internal_keys='CharacterName/portrait/voice/ScenarioLabel/Categolly/Localize keys, files, font resource names and language identifiers remain unchanged.'), key_coverage='key_coverage.json', native_surface=evidence, metadata=report, ledger=dict(entries=len(ledger), surfaces=dict(collections.Counter((r['surface'] for r in ledger))), sha256=hashlib.sha256((P / 'ui_ledger.jsonl').read_bytes()).hexdigest()), runtime_tested=False, game_launched=False, independent_saved_readback=saved_evidence)
    write('native_evidence.json', native)
    old = json.loads((P / 'status.json').read_text('utf8'))
    old.update(stage='UI_frozen_ready_for_saved_package_validation', preliminary_only=False, ui_ledger=native['ledger'], metadata=report, pending_native_consumer_checks=0, independent_saved_readback=saved_evidence, remaining=['parent final merged package readback'], runtime_tested=False)
    write('status.json', old)
    print(json.dumps(dict(ledger=native['ledger'], metadata=report, native_surface=evidence), ensure_ascii=False))
if __name__ == '__main__':
    main()
