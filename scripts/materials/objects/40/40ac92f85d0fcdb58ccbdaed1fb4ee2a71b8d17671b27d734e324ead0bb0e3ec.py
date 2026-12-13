"""Conservative display-only grammar for this game's condition/hint labels."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e88f288efb as _ptp_config
from project_common import *
import re
from supplementary_translations import LEXICON, pairs
pairs(_ptp_config.value('text_data_f0ddc75e00'))
GRAMMAR = _ptp_config.value('grammar_07726489ff')
ABBREVIATIONS = _ptp_config.value('abbreviations_7c558acfd4')

def translate_condition(source, lexicon):
    if source in lexicon:
        return lexicon[source]
    if re.fullmatch('\\d+歳', source):
        return source[:-1] + '岁'
    text = source
    words = {**GRAMMAR, **lexicon}
    words = {k: v for k, v in words.items() if len(k) >= 2}
    pattern = re.compile('|'.join((re.escape(s) for s in sorted(words, key=len, reverse=True))))
    text = pattern.sub(lambda m: words[m[0]], text)
    text = text.replace('済', '已完成').replace('告発', '告发').replace('転覆', '颠覆').replace('習熟', '熟练')
    text = text.replace('対', '对').replace('指南', '指导').replace('正解', '正确')
    text = re.sub('([ヴタリロサグモテルトユ正広神])(?=[「好印愛友讨已御魔王对与・+＆&])', lambda m: ABBREVIATIONS[m[0]], text)
    text = re.sub('(?<=[+＆&])([ヴタリロサグモテルトユ])(?=[+＆&\\d])', lambda m: ABBREVIATIONS[m[0]], text)
    if re.search('[\\u3040-\\u30ff\\uff66-\\uff9f]', text):
        return None
    return text
