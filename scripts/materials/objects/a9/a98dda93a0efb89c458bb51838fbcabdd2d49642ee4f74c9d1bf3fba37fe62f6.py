"""Context-reviewed supplements authored in this conversation; no translation API."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import re

def canonical(s):
    return re.sub('[\\s\\u3000]+', '', s)
NAMES = _ptp_config.value('names_6b5aabd04f')
UI_PAIRS = _ptp_config.value('ui_pairs_8e28ed57e2')
UI = {canonical(k): v for k, v in UI_PAIRS.items()}
CHAPTER = _ptp_config.value('chapter_8389a2dde4')
REPAIRS = _ptp_config.value('repairs_e6c03abaa3')
ENGLISH_SUBTITLES = _ptp_config.value('english_subtitles_ed5054d2fb')
