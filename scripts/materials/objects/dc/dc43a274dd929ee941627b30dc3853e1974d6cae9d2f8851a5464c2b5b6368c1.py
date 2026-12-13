"""Reviewed GHP names and the displays omitted from the story translation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
import unicodedata
from bws_display_translations import SYSTEM as BWS_SYSTEM, OPTION
CORE = _ptp_config.value('core_238e9ef2eb')
ROLES = _ptp_config.value('roles_ffc2d67fff')

def nameplate(source):
    value = source
    for jp, zh in sorted({**CORE, **ROLES}.items(), key=lambda p: -len(p[0])):
        value = value.replace(jp, zh)
    value = value.replace('＆', '＆').replace('２人', '两人').replace('３人', '三人')
    value = value.replace('父', '父亲') if source == '皐月父' else value
    if source in ('皐月母', '幸斗母'):
        value += '亲'
    value = re.sub('[Ａ-Ｚ０-９]', lambda m: unicodedata.normalize('NFKC', m[0]), value)
    assert not re.search('[\\u3040-\\u30ff]', value), (source, value)
    return value
SYSTEM = dict(BWS_SYSTEM, IDS_TITLE='Glass Heart Princess', IDS_CONF_STOP_DATE_PLAY='结束约会回放。#n确定吗？')
SYSTEM.update(_ptp_config.value('text_mapping_cf50d82cf2'))
OPTION = dict(OPTION, IDS_OPTION_INFO='调整游戏设置', IDS_OPTION_INIT_CHECK_TAB='重置当前页面的设置吗？', IDS_OPTION_TAIL='调整游戏设置')
NAME_ENTRY = _ptp_config.value('name_entry_f67546cba5')
HELP = dict(zip('HELP_OK HELP_ADVANCE HELP_BACK HELP_SENTAKU HELP_CHANGE HELP_INIT HELP_RESULT HELP_END HELP_PLAY HELP_SCENE HELP_RETURNGAME HELP_HELPONOFF HELP_NEXT HELP_SUB HELP_STOP HELP_FIX HELP_NEXTPAGE HELP_DELETE HELP_RETURNTITLE HELP_SCROLL HELP_FLICK HELP_PINCHOUT HELP_PINCHIN HELP_SYSTEMMENU'.split(), _ptp_config.value('text_data_32678a32c3').split()))
HELP.update(HELP_TARGET_SELECT='#Icon[12]点击图标，#n选择并确认角色。#n#n#Icon[9]选择 #Icon[1]确定', HELP_COLLECT_SELECT='点击图标，#n选择并确认角色。#n#n#Icon[9]选择 #Icon[1]确定', HELP_STANDBY_SELECT='点击图标，#n选择并确认角色。#n#n#Icon[9]选择 #Icon[1]确定')
GAME = _ptp_config.value('game_89d75776cc')
NATIVE = _ptp_config.value('native_316b0abb9e')
UI = _ptp_config.value('ui_99fabe574f')

def ui_text(source):
    marks = re.findall('#[A-Za-z]+\\[[^\\]]*\\]', source)
    plain = re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', source)
    if plain in UI:
        return ''.join(marks) + UI[plain]
    if not re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', plain):
        return source
    raise KeyError(source)
