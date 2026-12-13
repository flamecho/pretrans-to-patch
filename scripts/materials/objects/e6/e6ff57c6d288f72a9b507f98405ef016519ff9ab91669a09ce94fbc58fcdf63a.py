"""Context-reviewed supplements authored in this conversation; no translation API."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80d1e9befa as _ptp_config
import re

def canonical(s):
    return re.sub('[\\s\\u3000]+', '', s)
NAMES = _ptp_config.value('names_b5e10c533c')
UI_PAIRS = _ptp_config.value('ui_pairs_a050ceee09')
UI = {canonical(k): v for k, v in UI_PAIRS.items()}
CHAPTER = _ptp_config.value('chapter_42d299b31d')
REPAIRS = _ptp_config.value('repairs_f756fdc83b')
ENGLISH_SUBTITLES = _ptp_config.value('english_subtitles_d79dc57f2c')
