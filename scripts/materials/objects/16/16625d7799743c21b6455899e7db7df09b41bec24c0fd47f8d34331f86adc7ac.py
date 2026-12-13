"""Reviewed Flower & Snow display strings; never use these for internal keys."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
from mouju_targets import HERO_CN, WORDS
ACTORS = {source: WORDS[source] for source in ('クラウス', 'クルト', 'ディルク', 'ゲルダ', 'ロッテ', 'ハンネス', 'ベルント', 'コルネリア', '劇場主', 'ザルディーネ', 'カトライア兵')}
ACTORS.update(_ptp_config.value('text_mapping_602d7388de'))
MENU = _ptp_config.value('menu_03e5307924')
NATIVE_UI = _ptp_config.value('native_ui_aa2ca9163f')

def speaker(source):
    prefix = '#Color[0]' if source.startswith('#Color[0]') else ''
    name = source.removeprefix(prefix)
    if not name or re.fullmatch('#Name\\[[12]\\]', name):
        return source
    if name in ACTORS:
        return prefix + ACTORS[name]
    base = name.rstrip('１２３４５６７８９０')
    return prefix + ACTORS[base] + name[len(base):]

def chapter(source):
    if source in MENU:
        return MENU[source]
    match = re.fullmatch('(第[０-９]+章)\u3000(.+)', source)
    if match:
        return match[1] + '\u3000' + ACTORS[match[2]]
    match = re.fullmatch('(\\S+?)[\u3000 ](アフター|日記[０-９]+|Extra|デート[０-９]+)', source)
    if match:
        lead, tag = match.groups()
        title = tag.replace('アフター', '后日谈').replace('日記', '日记').replace('デート', '约会').replace('Extra', '番外')
        return ACTORS[lead] + '\u3000' + title
    if source.startswith('フランツの手記'):
        return '弗兰茨的手记' + source.removeprefix('フランツの手記')
    return source

def unlock_notice(source):
    prefix = '#Color[0]' if source.startswith('#Color[0]') else ''
    text = source.removeprefix(prefix).strip()
    for left, right in sorted(ACTORS.items(), key=lambda item: -len(item[0])):
        text = text.replace(left, right)
    for left, right in (('Ｎｅｗ\u3000Ｓｃｅｎａｒｉｏ！', '新剧情！'), ('ＥｘＳｉｄｅＳｔｏｒｙ２の', '番外剧情２：'), ('のアフターストーリー', '后日谈'), ('サイドストーリー', '支线剧情'), ('デート', '约会'), ('イベント', '事件'), ('が開放されました。', '已解锁。')):
        text = text.replace(left, right)
    return prefix + text
