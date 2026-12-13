"""Model-authored game terminology; used only on approved visible text fields."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
import re
PRESERVE = {'【剧本】\n今井 みゆき\n野村 奈美\n門奈 圭': 'Staff personal names retain their official spelling; translated heading already present.', 'あああ': 'Inactive prototype sample, not narrative; retain placeholder.', 'ああああ': 'Inactive prototype sample, not narrative; retain placeholder.'}
TERMS = dict((line.split('|', 1) for line in _ptp_config.value('text_data_6d45591788').strip().splitlines()))
TERMS = {k.replace('\\n', '\n'): v.replace('\\n', '\n') for k, v in TERMS.items()}
TERMS.update(dict((line.split('|', 1) for line in _ptp_config.value('text_data_24ffc03ebb').strip().splitlines())))
TERMS.update(_ptp_config.value('text_mapping_1615fbad23'))

def translate(text):
    ending = '\n' if text.endswith('\n') else ''
    key = text.rstrip('\n')
    if key in TERMS:
        return TERMS[key] + ending
    match = re.fullmatch('(恋愛|宿命)END([１２12])', key)
    if match:
        return ('恋爱' if match[1] == '恋愛' else '宿命') + '结局' + match[2] + ending
    if re.fullmatch('OX\\s*\\n[0-9]+~[0-9]+', key):
        return key.replace('OX', '判断题') + ending
    if '（アニメ付き）' in key:
        base = translate(key.replace('（アニメ付き）', ''))
        if base is not None:
            return base + '（含动画）' + ending
    match = re.fullmatch('(.+?)ハウス（(ベースカラー|ミックスカラー)([12])）', key)
    if match:
        name = translate(match[1]) or _ptp_config.value('text_mapping_6b0479bd86').get(match[1])
        if name:
            return name + '小屋（' + ('基本配色' if match[2] == 'ベースカラー' else '混合配色') + match[3] + '）' + ending
    for suffix, translated in (('エピローグ', '尾声'), ('END', '结局'), ('３章', '第3章'), ('４章', '第4章')):
        if key.endswith(suffix):
            base = translate(key[:-len(suffix)])
            if base is not None or key[:-len(suffix)] in ('尊', '月人', '陽'):
                return (base or key[:-len(suffix)].replace('陽', '阳')) + translated + ending
    match = re.fullmatch('(.+?)を(?:設置して)?([０-９0-9]+)個販売しよう', key)
    if match and translate(match[1]):
        return '出售' + match[2] + '份' + translate(match[1]) + ending
    match = re.fullmatch('商品を([０-９0-9]+)個設置しよう', key)
    if match:
        return '摆放' + match[1] + '件商品' + ending
    match = re.fullmatch('商品を売ってコインを([０-９0-9]+)獲得しよう', key)
    if match:
        return '出售商品，获得' + match[1] + '金币' + ending
    return None
