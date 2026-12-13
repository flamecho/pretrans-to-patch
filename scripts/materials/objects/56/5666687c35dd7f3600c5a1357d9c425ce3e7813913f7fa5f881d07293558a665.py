import _ptp_source_config_c2377310ae as _ptp_config
import json
import re
from project import *
TRANSLATIONS = _ptp_config.value('translations_6f579f0a0f')

def main():
    entries = json.loads((WORK / 'managedui_native_literals.json').read_text('utf-8'))
    permitted = {'Scenes.CardGetScene', 'Scenes.NameEntryScene', 'Scenes.HistoryScene', 'Setting.SettingManager', 'Scenes.SaveLoadScene', 'Scenes.mvSaveLoadScene', 'Scenes.AdvMenuScene', 'mv_UnityVita.mvUnityVitaSaveLoadManager'}
    plan = []
    for record in entries:
        if record['type'] not in permitted or record['source'] not in TRANSLATIONS:
            continue
        plan.append({key: record[key] for key in ('method_token', 'il_offset', 'source', 'type', 'method')} | {'assembly': 'Assembly-CSharp.dll', 'target': TRANSLATIONS[record['source']], 'provenance': 'direct_model_supplement_verified_native_display_consumer'})
    types = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
    for typ in types:
        if not re.fullmatch('Sqt\\.(HM|SM|DC|EVE)\\.keyvalue', typ['type']):
            continue
        method = next((m for m in typ['methods'] if m['name'] == '.cctor'))
        instruction = next((i for i in method['instructions'] if i['offset'] == 61))
        assert instruction['op'] == 'ldsfld' and instruction['operand'] == 'System.String System.String::Empty'
        plan.append({'assembly': 'Assembly-CSharp.dll', 'method_token': method['token'], 'il_offset': 61, 'source': '', 'source_op': 'ldsfld', 'source_operand': instruction['operand'], 'target': '千寻', 'target_op': 'ldstr', 'table': typ['type'], 'column': 'value', 'row': 0, 'provenance': 'approved_supplement_default_name_donor_equivalent', 'reason': 'New-game keyvalue initializer only. Existing saved keyvalue rows overwrite these defaults in TitleManager.InitializeTitleData after Initialize then Deserialize; custom names are not replaced.'})
    save(WORK / 'managedui_native_plan.json', plan)
    print('native scope entries', len(plan))
    for entry in plan:
        print(f"{entry['method_token']:08x}:{entry['il_offset']:04x}", repr(entry['source']), '=>', repr(entry['target']))
if __name__ == '__main__':
    main()
