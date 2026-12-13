"""Beasts and Princesses display vocabulary, with project-specific name spellings."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
import unicodedata
from beasts_variants import FULL, NICK
from USER_SUPPLIED_GITHUB_TOKEN import HELP as COMMON_HELP, NAME_ENTRY as COMMON_NAME
from USER_SUPPLIED_GITHUB_TOKEN import OPTION as COMMON_OPTION, SYSTEM as COMMON_SYSTEM
ACTORS = _ptp_config.value('text_mapping_b54a38ade8')
ROLES = _ptp_config.value('roles_92e96d449c')
NAME_TERMS = re.compile('|'.join(map(re.escape, sorted(ACTORS | ROLES, key=len, reverse=True))))

def nameplate(source):
    if source in ('#Name[1]', '#Name[2]', '？？？'):
        return source
    if source in ('２人', '３人'):
        return _ptp_config.value('text_mapping_c65e66a4dc')[source]
    result = NAME_TERMS.sub(lambda match: ACTORS.get(match[0], ROLES.get(match[0])), source)
    return re.sub('[０-９]', lambda match: unicodedata.normalize('NFKC', match[0]), result)
HELP = dict(COMMON_HELP, HELP_HELPONOFF='开关操作说明')
NAME_ENTRY = dict(COMMON_NAME, IDS_NAME_FENCE='姓名：%s#n昵称：%s#n')
OPTION = dict(COMMON_OPTION, IDS_OPTION_INIT_CHECK_TAB='将当前页面的设置#n恢复为默认值吗？')
SYSTEM = dict(COMMON_SYSTEM, IDS_TITLE='猛兽们与公主', IDS_CONF_STOP_EXTRAS_FD='返回特别短篇选择。#n确定吗？', IDS_SUB_REWIND_CHECK='回到这个场景。#n确定吗？', IDS_NOVEL_LOG='#n独白', IDS_SELECT_TEXT='『选项』#n', IDS_SELECT_LOG_TIMEOUT='时间到#n', IDS_SELECT_NEXT='\u3000下一页', IDS_SELECT_PREV='\u3000上一页')
GAME = _ptp_config.value('game_1f270667c6')
for key, actor, animal, book in (('RYSZARD', '理夏德', '白马', ''), ('LUDWIK', '卢德维克', '猎犬', ''), ('MIAS', '米亚修', '金丝雀', ''), ('JOZEF', '尤泽夫', '熊', ''), ('HENRYK', '亨里克', '天鹅', '变成天鹅的王子'), ('CZARODZIEJ', '莱玛', '白鼬', '被龙夺走心的魔术师')):
    items = (f'・《{book}》#n' if book else '') + f'・{animal}玩偶#n・《{actor}的日记》'
    GAME[f'IDS_GAME_ALERT_OPEN_EXTRA_{key}'] = '以下物品已加入主角的书架。#n' + items
    GAME[f'IDS_GAME_ALERT_OPEN_FMMS_{key}'] = f'特别内容中新增了{animal}玩偶。'
    GAME[f'IDS_GAME_ALERT_OPEN_SSS_{key}'] = f'特别内容中新增了{actor}的特别短篇。'
TABLES = {'strGame.gstr': GAME, 'strKeyHelp.gstr': HELP, 'strNameEntry.gstr': NAME_ENTRY, 'strOption.gstr': OPTION, 'strSystem.gstr': SYSTEM}
