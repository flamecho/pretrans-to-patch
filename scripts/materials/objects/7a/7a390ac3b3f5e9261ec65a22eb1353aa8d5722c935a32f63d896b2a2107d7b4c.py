"""Character-name translations for Senjou no Waltz."""
import _ptp_source_config_e4007157ff as _ptp_config
import re
DEFAULT_NAME_FIELDS = ({'file': 'script/0', 'command_offset': 190888, 'data_offset': 190960, 'source': 'ラン', 'translation': '兰'}, {'file': 'script/0', 'command_offset': 190972, 'data_offset': 191044, 'source': 'ラン ', 'translation': '兰 '})
NAME_TRANSLATIONS = _ptp_config.value('name_translations_4d9ec16111')
NUMBERED_NAMES = ((re.compile('^生徒([０-９0-9]+)$'), '学生'), (re.compile('^傭兵([０-９0-9]+)$'), '佣兵'), (re.compile('^兵士([０-９0-9]+)$'), '士兵'), (re.compile('^犯人([０-９0-9]+)$'), '犯人'), (re.compile('^強盗([０-９0-9]+)$'), '强盗'), (re.compile('^露店商([０-９0-9]+)$'), '摊贩'), (re.compile('^団員([０-９0-9]+)$'), '团员'), (re.compile('^客([０-９0-9]+)$'), '客'), (re.compile('^上官([０-９0-9]+)$'), '长官'), (re.compile('^見張り([０-９0-9]+)$'), '守卫'), (re.compile('^酔客([０-９0-9]+)$'), '醉客'), (re.compile('^ロムア兵([０-９0-9]+)$'), '罗姆亚兵'), (re.compile('^ロムア軍([０-９0-9]+)$'), '罗姆亚军'), (re.compile('^反乱軍([０-９0-9]+)$'), '叛军'), (re.compile('^革命軍([０-９0-9]+)$'), '革命军'), (re.compile('^城の衛兵([０-９0-9]+)$'), '城堡卫兵'), (re.compile('^幼い少女([０-９0-9]+)$'), '小女孩'), (re.compile('^幼い少年([０-９0-9]+)$'), '小男孩'), (re.compile('^村の青年([０-９0-9]+)$'), '村中青年'), (re.compile('^村の男([０-９0-9]+)$'), '村民'), (re.compile('^村の主婦([０-９0-9]+)$'), '村中主妇'), (re.compile('^取り巻き([０-９0-9]+)$'), '跟班'), (re.compile('^傭兵隊員([０-９0-9]+)$'), '佣兵队员'))

def translated_name(source):
    if source in NAME_TRANSLATIONS:
        return NAME_TRANSLATIONS[source]
    for pattern, target in NUMBERED_NAMES:
        match = pattern.fullmatch(source)
        if match:
            return target + str(int(match.group(1)))
    return None
WIDTH_CONSTRAINED_NAMES = _ptp_config.value('width_constrained_names_202c57b61b')

def width_constrained_name(source):
    if source in WIDTH_CONSTRAINED_NAMES:
        return WIDTH_CONSTRAINED_NAMES[source]
    for pattern, target in ((re.compile('^ロムア兵([０-９0-9]+)$'), '罗姆亚兵'), (re.compile('^客([０-９0-9]+)$'), '客'), (re.compile('^酔客([０-９0-9]+)$'), '醉客')):
        match = pattern.fullmatch(source)
        if match:
            return target + str(int(match.group(1)))
    return None
