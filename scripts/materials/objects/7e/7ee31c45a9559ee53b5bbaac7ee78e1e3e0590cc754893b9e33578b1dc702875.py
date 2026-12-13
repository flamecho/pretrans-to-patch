raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
import json
from project import WORK, save, log
types = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
by_type = {t['type']: t for t in types}

def method(typ, name):
    return next((m for m in by_type[typ]['methods'] if m['name'] == name))

def instructions(m):
    x = m['instructions'] or []
    return x if isinstance(x, list) else [x]
load = method('Setting.SettingManager', 'Load')
blocks = []
current = None
group = ''
for i, ins in enumerate(instructions(load)):
    op, v = (ins['op'], ins['operand'])
    if op == 'newobj' and v == 'System.Void Setting.TextBoxSetting/TextBox::.ctor()':
        current = {'init_offset': ins['offset'], 'fields': []}
        blocks.append(current)
        group = ''
    if current is None:
        continue
    if op == 'ldflda':
        group = v.split('::')[-1]
    if op == 'stfld' and v:
        prev = instructions(load)[max(0, i - 5):i]
        constants = [x for x in prev if x['op'].startswith('ldc.') or x['op'] == 'ldstr']
        const = constants[-1] if constants else None
        field = v.split('::')[-1]
        entry = {'field': f'{group}.{field}' if op == 'stfld' and 'SettingFont::' in v or 'SettingPoint::' in v else field, 'offset': ins['offset']}
        if const:
            if const['op'] == 'ldc.i4.m1':
                value = -1
            elif const['op'].startswith('ldc.i4.') and const['op'] != 'ldc.i4.s':
                value = int(const['op'].split('.')[-1])
            else:
                value = const['operand']
            entry['value'] = value
        if 'TextBoxSetting/TextBox::type' in v:
            current['type'] = value
        current['fields'].append(entry)
    if op == 'callvirt' and v == 'System.Void System.Collections.Generic.List`1<Setting.TextBoxSetting/TextBox>::Add(Setting.TextBoxSetting/TextBox)':
        current = None
selected_types = ['Objects.Text', 'Objects.TextLetter', 'Objects.TextBox', 'Objects.DecorativeText', 'mv_PspDef.PspDef', 'mv_Unity.mvUnityTextMesh', 'mv_Unity.mvUnityText', 'Scenario.ScenarioParser', 'Scenario.ElementParser', 'Scenario.PBCommand', 'Scenario.WaitCommand']
relevant_names = {'GetNextLetterPositonGap_LeftToRight', 'GetWidth', 'GetHeight', 'GetCharAreaWidth', 'SetWidth', 'SetHeight', 'CreateLetter', 'Draw_Normal', 'DoBreak', 'GetCharacterAreaWidth2', 'ConvFontSize', 'SetCharacterSize', 'SetLineSpacing', 'InitializeTextBox', 'EndText', 'AddString', 'Parse', 'Execute'}
selected = []
for typ in selected_types:
    if typ not in by_type:
        continue
    for m in by_type[typ]['methods']:
        if m['name'] in relevant_names:
            selected.append({'type': typ, **m})
save(WORK / 'native_layout_evidence.json', {'runtime_tested': False, 'setting_method_token': load['token'], 'textboxes': blocks, 'methods': selected, 'metric_formula': 'advance * logical_font_size * (16/22) * m_PixelScale; m_PixelScale=0.1', 'patch_site': {'method_token': int('06001659', 16), 'il_offset': 11, 'source_op': 'call', 'source_operand': 'System.Single mv_PspDef.PspDef::GetCharacterAreaWidth2(System.Single)', 'proposal': 'Replace area-width calculation with exact final per-codepoint atlas advance * logical_size * 16/220; preserve m_CharDrawWidth/m_CharAreaHeight and all line spacing.'}})
print(json.dumps(blocks, ensure_ascii=False, indent=2))
log(_ptp_config.value('text_data_4364c0ece2'))
