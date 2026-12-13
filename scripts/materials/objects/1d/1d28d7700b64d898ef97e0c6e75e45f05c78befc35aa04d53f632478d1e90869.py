"""Visible ending credits: translate roles/titles, retain credited personal names."""
import _ptp_source_config_0a3046901b as _ptp_config
import re
HEADINGS = dict((line.split('|', 1) for line in _ptp_config.value('text_data_7ef7c5f009').strip().splitlines()))
NAMES = _ptp_config.value('names_ddc3e6395a')
SONGS = _ptp_config.value('songs_c2cb68de1d')

def translate_credit(text):
    result = text
    for source, target in HEADINGS.items():
        result = result.replace('【' + source + '】', '【' + target + '】')
    result = result.replace(_ptp_config.value('original_text_d9be23dd33'), _ptp_config.value('replacement_text_9da9548464')).replace(_ptp_config.value('original_text_9551335a80'), _ptp_config.value('replacement_text_65070eb85e'))
    for source, target in SONGS.items():
        result = result.replace('「' + source + '」', '「' + target + '」')
    for source, target in sorted(NAMES.items(), key=lambda r: -len(r[0])):
        result = re.sub('(^[ \\t]*(?:Vocal：)?)' + re.escape(source) + '(?=：|（CV|\\s*$)', lambda m: m[1] + target, result, flags=re.MULTILINE)
    for source, target in (('Vocal：', '演唱：'), ('作詞・作曲：', '作词、作曲：'), ('作詞・曲：', '作词、作曲：'), ('作編曲：', '作曲、编曲：'), ('作曲：', '作曲：'), ('作詞：', '作词：'), ('編曲：', '编曲：'), ('制作協力：', '制作协助：'), ('歌：', '演唱：'), ('CV.', '配音：'), ('CV：', '配音：')):
        result = result.replace(source, target)
    return result
