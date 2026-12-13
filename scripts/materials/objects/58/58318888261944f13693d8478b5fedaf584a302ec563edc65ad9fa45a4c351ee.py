"""Only actual prompt/display literals; internal Japanese keys stay intact."""
import _ptp_source_config_c2377310ae as _ptp_config
from project import ROOT, SOURCE_DLL, load, save, log, sha
MESSAGES = _ptp_config.value('messages_a51277dc41')
DISPLAY_NAME_MAP = _ptp_config.value('display_name_map_bbc7748e4e')

def main():
    methods = load(ROOT / 'extract/managed_methods.json')
    plan, seen = ([], set())
    for method in methods:
        if method['owner'].startswith('Sqt.'):
            continue
        owner, name = (method['owner'], method['name'])
        for instruction in method['il']:
            if instruction['op'] != 'ldstr':
                continue
            source = instruction['arg']['str']
            target = None
            if source in MESSAGES and owner in ('Setting.SettingManager', 'Scenes.NameEntryScene', 'Scenes.HistoryScene', 'Scenes.AdvMenuScene', 'Scenes.mvSaveLoadScene', 'Scenes.SaveLoadScene'):
                target = MESSAGES[source]
                seen.add(source)
            if (owner, name) in (('Scenes.ScenarioScene', 'OnTextBoxButtonDown'), ('mv_UnityVita.mvUnityVitaSaveLoadManager', 'MenuListSave')):
                target = DISPLAY_NAME_MAP.get(source, target)
                if source == '日目':
                    target = '日'
                elif source == 'セーブデータ999\n':
                    target = '存档999\n'
            if owner == 'mv_UnityVita.mvUnityVitaSaveLoadManager':
                if source == 'システムデータ\x00':
                    target = '系统数据\x00'
                elif source == '「TOKYO ヤマノテ BOYS for V FAN DISC」のシステムデータです。\x00':
                    target = '《TOKYO 山手 BOYS for V FAN DISC》的系统数据。\x00'
                elif source == 'TOKYO ヤマノテ BOYS for V FAN DISC\x00':
                    target = 'TOKYO 山手 BOYS for V FAN DISC\x00'
            if target is not None and target != source:
                header_size = method['il'][0]['offset']
                assert header_size in (1, 12)
                plan.append({'method_token': int(method['token'], 16), 'owner': owner, 'method': name, 'il_offset': instruction['offset'] - header_size, 'dncil_raw_offset': instruction['offset'], 'source': source, 'target': target, 'source_op': 'ldstr', 'provenance': 'current_model_direct_system_message_translation_no_external_api'})
    assert seen == set(MESSAGES), set(MESSAGES) - seen
    save(ROOT / 'translation/native_message_plan.json', plan)
    save(ROOT / 'translation/source_dll_lock.json', {'path': str(SOURCE_DLL), 'sha256': sha(SOURCE_DLL)})
    save(ROOT / 'extract/nonvisible_managed_string_decisions.json', {'preserve_internal': ['Scenario.MapCommand.PLACE_NAME_TABLE: GetAreaName compares source map target keys', 'VSBar.VSBar.VS_NAME_TABLE_*: partner identity lookup, not displayed strings', 'Scenes.IfDateData.c_IfDataCharaData.charaName: constructs script block names', 'Scenes.HistoryScene.OtherUV その他 sentinel and all history table names: lookup-only', 'Sqt.*.tips.kana: WordScene reads but never adds kana to displayed Text', 'Sqt.* flags, scenario names, kanatype, resource names and animation name 拡大'], 'native_os_trophy': 'TROPHY.TRP separately inventoried; not an Assembly-CSharp text field', 'offset_convention': 'dncil includes tiny/fat method header; subtract header before dnlib selection'})
    log(f'另补{len(plan)}处原生系统提示/存读档显示文字；已区分地图、日期问候、好感度和历史头像的日文内部键，保持这些键不变。')
if __name__ == '__main__':
    main()
