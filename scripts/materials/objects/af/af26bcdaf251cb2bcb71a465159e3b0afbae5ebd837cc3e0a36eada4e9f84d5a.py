"""GHP chapter, skill and conversation captions; original s_ keys stay intact."""
import _ptp_source_config_4926b2fba5 as _ptp_config
import re
import unicodedata
from USER_SUPPLIED_GITHUB_TOKEN import CORE
LABEL_REFS = {8684, 8732, 8908, 168736, 187868, 236156, 62612, 62660}
WORDS = _ptp_config.value('words_9786aca1d4')

def menu_label(source):
    assert not source.startswith('s_')
    target = source
    for jp, zh in sorted({**CORE, **WORDS}.items(), key=lambda row: -len(row[0])):
        target = target.replace(jp, zh)
    target = re.sub('[Ａ-Ｚ０-９]', lambda m: unicodedata.normalize('NFKC', m[0]), target)
    assert not re.search('[\\u3040-\\u30ff]', target), (source, target)
    return target
