"""GHP chapter, skill and conversation captions; original s_ keys stay intact."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import re
import unicodedata
from ghp_display_translations import CORE
LABEL_REFS = {8684, 8732, 8908, 168736, 187868, 236156, 62612, 62660}
WORDS = _ptp_config.value('words_ebdc31f661')

def menu_label(source):
    assert not source.startswith('s_')
    target = source
    for jp, zh in sorted({**CORE, **WORDS}.items(), key=lambda row: -len(row[0])):
        target = target.replace(jp, zh)
    target = re.sub('[Ａ-Ｚ０-９]', lambda m: unicodedata.normalize('NFKC', m[0]), target)
    assert not re.search('[\\u3040-\\u30ff]', target), (source, target)
    return target
