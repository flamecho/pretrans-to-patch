"""Title-specific Chinese strings for the Shinobi Koi Utsutsu Switch patch."""
import _ptp_source_config_e4007157ff as _ptp_config
import re
CHARACTER_NAMES = _ptp_config.value('character_names_a85ffc9e86')
SHORT_NAMES = _ptp_config.value('short_names_d4396b3b55')
NAME_TERMS = _ptp_config.value('name_terms_c3573e49ff')
_NAME_REPLACEMENTS = tuple(sorted(NAME_TERMS.items(), key=lambda item: len(item[0]), reverse=True))
_COLOR = re.compile('#Color\\[[^\\]]+\\]')
_MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')

def translate_name_text(text):
    result = text
    for source, target in _NAME_REPLACEMENTS:
        result = result.replace(source, target)
    result = result.replace('＆', '、').replace('・', '·')
    result = result.replace('先生', '老师').replace('生徒', '学生')
    result = result.replace('壱', '一').replace('弐', '二').replace('参', '三').replace('伍', '五')
    return result
NAMEPLATE_TERMS = _ptp_config.value('nameplate_terms_3eea578777')
_NAMEPLATE_REPLACEMENTS = tuple(sorted(NAMEPLATE_TERMS.items(), key=lambda item: len(item[0]), reverse=True))

def translate_nameplate_text(text):
    result = text
    for source, target in _NAMEPLATE_REPLACEMENTS:
        result = result.replace(source, target)
    result = translate_name_text(result)
    result = result.replace('の', '的').replace('と', '和').replace('たち', '们')
    result = result.replace('らしき', '看似').replace('候補', '候选')
    result = result.replace('陽気な', '开朗的').replace('おかみ', '老板娘')
    return result
GLOSSARY_TERMS = _ptp_config.value('glossary_terms_bb84597b09')
GLOSSARY_MAX_LINE_CHARS = 15
GLOSSARY_BREAK_PUNCTUATION = set('，。！？!?；：、')
GLOSSARY_OPENING_PUNCTUATION = set('「『（([{“‘《〈【')
GLOSSARY_CLOSING_PUNCTUATION = set('」』）)]}、。，．！？!?；：”’》〉】')

def _wrap_dictionary_paragraph(text, max_chars):
    lines = []
    remaining = text
    while len(remaining) > max_chars:
        boundaries = [boundary for boundary in range(max_chars - 4, max_chars + 1) if boundary > 0 and remaining[boundary - 1] not in GLOSSARY_OPENING_PUNCTUATION and (remaining[boundary] not in GLOSSARY_CLOSING_PUNCTUATION) and (not (remaining[boundary - 1].isascii() and remaining[boundary - 1].isalnum() and remaining[boundary].isascii() and remaining[boundary].isalnum()))]
        preferred = [boundary for boundary in boundaries if remaining[boundary - 1] in GLOSSARY_BREAK_PUNCTUATION]
        if preferred:
            split_at = preferred[-1]
        elif boundaries:
            split_at = boundaries[-1]
        else:
            split_at = max_chars
        lines.append(remaining[:split_at])
        remaining = remaining[split_at:]
    lines.append(remaining)
    return lines

def wrap_dictionary_description(text, max_chars=GLOSSARY_MAX_LINE_CHARS):
    return '#n'.join((line for paragraph in text.split('#n') for line in _wrap_dictionary_paragraph(paragraph, max_chars)))
GLOSSARY_INLINE_ALIASES = _ptp_config.value('glossary_inline_aliases_e41a7331c2')
GLOSSARY_DESCRIPTIONS = _ptp_config.value('glossary_descriptions_aee73a53ad')
DISCIPLINE_WORDS = _ptp_config.value('discipline_words_a4d13d6b4b')
DISCIPLINE_DESCRIPTION = '根据选择的词语，心动值的增幅会有所不同。'
KEY_HELP = _ptp_config.value('key_help_6f08f078af')
GAME_UI = _ptp_config.value('game_ui_3a27dc9ca5')
OPTION_TEXT = _ptp_config.value('option_text_4aff203c56')
OPTION_BY_KEY = {'IDS_OPTION_CONFIG_VOLUME_VOICE': '设置角色语音音量'}
SYSTEM_UI = _ptp_config.value('system_ui_ab2171c497')
NAME_ENTRY_UI = _ptp_config.value('name_entry_ui_36c96e6549')
NAME_VARIANT_TRANSLATIONS = _ptp_config.value('name_variant_translations_b06dc2f5c6')
TUTORIAL_TRANSLATIONS = _ptp_config.value('tutorial_translations_3cb9571253')

def translate_gstr(filename, row):
    key, source = (row['key'], row['value'])
    if not source:
        return None
    if filename == 'strKeyHelp.gstr':
        return KEY_HELP.get(key)
    if filename == 'strGame.gstr':
        return GAME_UI.get(key) or translate_name_text(source)
    if filename == 'strNameEntry.gstr':
        return NAME_ENTRY_UI.get(key)
    if filename == 'strSystem.gstr':
        return SYSTEM_UI.get(key)
    if filename == 'strOption.gstr':
        if key in ('IDS_OPTION_SOUND_ITEM', 'IDS_OPTION_VOICE_VOL_ITEM'):
            return source
        return OPTION_BY_KEY.get(key) or OPTION_TEXT.get(source)
    return None

def translate_gbin(filename, row, column, source):
    if filename == 'dbDictionary.gbin':
        if column == 8:
            return GLOSSARY_TERMS.get(source)
        if column == 24:
            description = GLOSSARY_DESCRIPTIONS.get(source)
            return wrap_dictionary_description(description) if description is not None else None
        if column == 16:
            return source
        return None
    if filename in ('dbDisciplineItem01.gbin', 'dbDisciplineItem02.gbin'):
        if column == 8:
            return DISCIPLINE_WORDS.get(source)
        if column == 24:
            return DISCIPLINE_DESCRIPTION if source else ''
        return None
    if filename in ('dbDisciplineData01.gbin', 'dbDisciplineData02.gbin', 'dbRewardOpen.gbin', 'dbAdvUiPicScrSelect.gbin'):
        if source == 'お試し':
            return '试用'
        return translate_collection_title(source)
    if filename == 'dbOptionVoice.gbin':
        if source == 'その他':
            return '其他'
        if source.startswith('女子生徒'):
            return translate_name_text(source)
        return translate_name_text(source)
    return None

def translate_collection_title(source):
    result = source
    for name, target in sorted(SHORT_NAMES.items(), key=lambda item: len(item[0]), reverse=True):
        result = result.replace(name, target)
    for suffix, target in (('卒業絵巻', '毕业绘卷'), ('勇士隊絵巻', '勇士队绘卷'), ('結婚絵巻', '婚礼绘卷'), ('ご褒美絵巻', '奖励绘卷'), ('絵巻', '绘卷')):
        result = result.replace(suffix, target)
    result = result.replace('ハーレム', '后宫')
    return result

def translate_dialogue_control_span(source):
    known = _ptp_config.value('known_57b50eafb2')
    return known.get(source)

def source_readings_visible_policy():
    return 'Glossary reading/index columns are retained; only title and explanation fields are translated.'
