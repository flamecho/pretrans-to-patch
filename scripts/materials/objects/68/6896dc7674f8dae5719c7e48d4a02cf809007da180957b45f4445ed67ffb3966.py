"""Reviewed display translations; runtime identifiers are handled separately."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from opencc import OpenCC
import re
SIMPLIFY = OpenCC('t2s')
NAME_WORDS = _ptp_config.value('name_words_f5e9e5711c')
NAME_WORDS.pop('の母')
NAME_WORDS.pop('の父')
NAME_PATTERN = re.compile('|'.join((re.escape(key) for key in sorted(NAME_WORDS, key=len, reverse=True))))

def nameplate(source):
    result = NAME_PATTERN.sub(lambda match: NAME_WORDS[match[0]], source)
    result = SIMPLIFY.convert(result)
    if source.endswith(('の母', 'の父')):
        result += '亲'
    if re.search('[\\u3040-\\u30ff]', result):
        raise ValueError('Untranslated nameplate: ' + source)
    return result
DISPLAY = _ptp_config.value('display_ae083afcb9')

def display(source):
    if source in DISPLAY:
        return DISPLAY[source]
    if re.fullmatch('[１２３４５６７８９]章', source):
        return '第' + str('１２３４５６７８９'.index(source[0]) + 1) + '章'
    if source.endswith('ルート'):
        return nameplate(source[:-3]) + '路线'
    numbered = re.fullmatch('(.*?)([①②③④⑤⑥⑦⑧⑨])', source)
    if numbered:
        stem, number = numbered.groups()
        if stem.startswith('高耶編もう一つの未来'):
            return '高耶篇\u3000另一种未来' + number
        if stem.startswith('黒雨編忘れじの日々'):
            return '黑雨篇\u3000难忘的日子' + number
        if stem in DISPLAY:
            return DISPLAY[stem] + number
    demos = _ptp_config.value('demos_76a16a0011')
    if source.strip() in demos:
        return demos[source.strip()] + ('\n' if source.endswith('\n') else '')
    if source.startswith('ダイアログメッセージ') or source.startswith('これはダイアログのメッセージです'):
        return '\n'.join(('对话消息示例' for _ in source.splitlines()))
    if source.startswith('あああ') or source.startswith('あいうえお'):
        return '\n'.join(('示例文字' * 5 for _ in source.splitlines()))
    if source == 'テキストTEXTtext':
        return '文字TEXTtext'
    if source.startswith('木星（もくせい）は'):
        return '木星是太阳系的第五颗行星，体积与质量均为太阳系行星之最。'
    return nameplate(source)
