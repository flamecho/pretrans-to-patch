"""Visible ending credits: translate roles/titles, retain credited personal names."""
import _ptp_source_config_2fa65da9ae as _ptp_config
import re
HEADINGS = dict((line.split('|', 1) for line in _ptp_config.value('text_data_69040d1414').strip().splitlines()))
NAMES = _ptp_config.value('names_7c49bec64a')
SONGS = _ptp_config.value('songs_b94c4391e4')

def translate_credit(text):
    result = text
    for source, target in HEADINGS.items():
        result = result.replace('【' + source + '】', '【' + target + '】')
    result = result.replace(_ptp_config.value('original_text_8ac84b8065'), _ptp_config.value('replacement_text_b143117f4d')).replace(_ptp_config.value('original_text_74403d9fbd'), _ptp_config.value('replacement_text_937894e36b'))
    for source, target in SONGS.items():
        result = result.replace('「' + source + '」', '「' + target + '」')
    for source, target in sorted(NAMES.items(), key=lambda r: -len(r[0])):
        result = re.sub('(^[ \\t]*(?:Vocal：)?)' + re.escape(source) + '(?=：|（CV|\\s*$)', lambda m: m[1] + target, result, flags=re.MULTILINE)
    for source, target in (('Vocal：', '演唱：'), ('作詞・作曲：', '作词、作曲：'), ('作詞・曲：', '作词、作曲：'), ('作編曲：', '作曲、编曲：'), ('作曲：', '作曲：'), ('作詞：', '作词：'), ('編曲：', '编曲：'), ('制作協力：', '制作协助：'), ('歌：', '演唱：'), ('CV.', '配音：'), ('CV：', '配音：')):
        result = result.replace(source, target)
    return result
