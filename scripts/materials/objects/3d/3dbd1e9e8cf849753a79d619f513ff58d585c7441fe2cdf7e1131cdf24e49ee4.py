"""Display-only supplements; native puzzle keys and script identifiers stay separate."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
from opencc import OpenCC
SIMPLIFY = OpenCC('t2s')
NAMES = _ptp_config.value('names_9ee15967bc')
NAME_PATTERN = re.compile('|'.join((re.escape(key) for key in sorted(NAMES, key=len, reverse=True))))

def nameplate(source):
    result = NAME_PATTERN.sub(lambda match: NAMES[match[0]], source)
    result = SIMPLIFY.convert(result)
    assert not re.search('[\\u3040-\\u30ff]', result), source
    return result
PROMPTS = _ptp_config.value('prompts_59e0374c7a')
UI = _ptp_config.value('ui_2540150499')

def ui(source):
    if source in UI:
        return UI[source]
    if source in PROMPTS:
        return PROMPTS[source]
    if source == 'その他の音声です':
        return '其他语音'
    if source.endswith('の音声です'):
        return nameplate(source[:-5]) + '的语音'
    if '%02d' in source and any((c in source for c in '年月日時分秒')):
        return source.replace('時', '时')
    match = re.fullmatch('[ＲR]スティックを([上下左右])方向に入力したときの動作を変更することができます', source)
    if match:
        return '可设置R摇杆向' + match[1] + '时的操作'
    match = re.fullmatch('タッチスクリーンを([上下左右])方向にフリックしたときの動作を変更することができます', source)
    if match:
        return '可设置触屏向' + match[1] + '滑动时的操作'
    chapter = re.fullmatch('(\\s*)(序章|[一二三四五六]章)', source)
    if chapter:
        return chapter[1] + chapter[2]
    chapters = _ptp_config.value('chapters_af187792c9')
    if source in chapters:
        return chapters[source]
    if source == '紗夜':
        return '纱夜'
    raise ValueError('Missing display translation: ' + source)
