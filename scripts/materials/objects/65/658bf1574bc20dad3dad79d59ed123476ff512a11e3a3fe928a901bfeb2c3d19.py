"""Bind serialized UI, display-only localization aliases and guarded CLI edits."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_d8ac133a9e as _ptp_config
from project_common import *
from collections import Counter
from copy import deepcopy
import re
from supplementary_translations import build_lexicon
from condition_translations import translate_condition
from manual_supplementary import add_manual
import textasset_translations

def main():
    lexicon = add_manual(build_lexicon())
    supplementary = load(ANALYSIS / 'supplementary-cells.prepared.json')
    for r in supplementary:
        if r['source'] != r['target_wording']:
            lexicon.setdefault(r['source'], r['target_wording'])
    lexicon.update(_ptp_config.value('text_mapping_40eee524fc'))
    for r in load(ANALYSIS / 'serialized-ui-text-candidates.json'):
        text = r['source'].strip()
        if text.startswith('【所感】') and text[4:] in lexicon:
            lexicon[text] = '【感想】' + lexicon[text[4:]]
    candidates, pending = ([], [])
    exclusion = []
    for row in load(ANALYSIS / 'serialized-ui-text-candidates.json'):
        source = row['source']
        if len(source) == 1 and re.fullmatch('[゠-ヿ]', source):
            exclusion.append({**row, 'reason': 'Kana input character, preserved input alphabet'})
            continue
        if source in ('゛', '゜'):
            exclusion.append({**row, 'reason': 'Kana input voicing control'})
            continue
        if 'oumi' in source and 'Audiobox' in source:
            exclusion.append({**row, 'reason': 'Original credited author/company/library names'})
            continue
        if len(source) > 400 and source.count('\n') > 30:
            exclusion.append({**row, 'reason': 'Original contributor/person/company credits, proper names preserved'})
            continue
        core = source.strip('\r\n')
        prefix = source[:len(source) - len(source.lstrip('\r\n'))]
        suffix = source[len(source.rstrip('\r\n')):]
        target = lexicon.get(source)
        if re.fullmatch('あ+', source):
            target = '啊' * len(source)
        if source.startswith('選定印の持ち主にして、六代目王候補。'):
            target = next((r['target_wording'] for r in supplementary if r['sheet'] == 'DicTbl{}' and r['key'] == '0' and (r['column'] == 'text')))
            target = target.replace('<br>', '\\n') + '\r\n'
        if target is None and core in lexicon:
            target = prefix + lexicon[core] + suffix
        if target is None:
            target = translate_condition(source, lexicon)
        if target is None:
            pending.append(row)
        elif target != source:
            candidates.append({**row, 'target_wording': target, 'provenance': 'Directly authored UI glossary, matched source and component selector'})
    aliases = {k: v for k, v in lexicon.items() if k != v and len(k) >= 2}
    aliases.update({k: lexicon[k] for k in ['声', '僕', '様']})
    name_map = {}
    for jp, choices in load(ANALYSIS / 'nameplate-candidates.json').items():
        if jp.startswith('&') or jp == choices[0][0]:
            continue
        name_map[jp] = choices[0][0]
    for key in ['レハト', 'ネセレ', 'アネキウス']:
        name_map[key] = lexicon[key]
    edits = []
    for rid, source, target in [(359, 'キャンセル', '取消'), (360, 'キャンセル', '取消'), (359, 'OK', '确定'), (360, 'OK', '确定'), (574, 'の月', '之月'), (574, 'の週', '之周'), (743, 'その他', '其他')]:
        edits.append({'assembly': 'Assembly-CSharp.dll', 'rid': rid, 'source': source, 'target': target})
    write(ANALYSIS / 'ui-cells.prepared.json', candidates)
    write(ANALYSIS / 'ui-cells.pending.json', pending)
    write(ANALYSIS / 'ui-preserved-fields.json', exclusion)
    write(ANALYSIS / 'display-localization-aliases.json', aliases)
    write(ANALYSIS / 'managed-transform-config.json', {'input': str(DATA / 'Managed'), 'output': str(ROOT / 'build/candidate-v2/The_Hand_of_the_Crownbearer_Data/Managed'), 'names': name_map, 'aliases': aliases, 'literals': edits})
    write(ANALYSIS / 'display-plan-report.json', {'ui_changed_fields': len(candidates), 'ui_pending': len(pending), 'explicitly_preserved_input_or_credit_fields': len(exclusion), 'display_aliases': len(aliases), 'managed_literal_edits': edits, 'internal_name_policy': 'NameTbl.chara, CharaTbl.name, CharacterName, dialogue Arg1 and resource/branch identifiers remain Japanese; display consumers localize them', 'runtime_tested': False})
    print('UI fields', len(candidates), 'pending', len(pending), 'preserved', len(exclusion), 'aliases', len(aliases))
    for row in pending:
        print(row['asset'], row['path_id'], repr(row['source']))
if __name__ == '__main__':
    main()
