"""Context-reviewed supplements authored in this conversation; no translation API."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import re

def canonical(s):
    return re.sub('[\\s\\u3000]+', '', s)
NAMES = _ptp_config.value('names_3e43694d33')
UI_PAIRS = _ptp_config.value('ui_pairs_2939b65a56')
UI = {canonical(k): v for k, v in UI_PAIRS.items()}
CHAPTER = _ptp_config.value('chapter_e41ae3ebf5')
REPAIRS = _ptp_config.value('repairs_74a2a47670')
ENGLISH_SUBTITLES = _ptp_config.value('english_subtitles_99fdda90ea')
