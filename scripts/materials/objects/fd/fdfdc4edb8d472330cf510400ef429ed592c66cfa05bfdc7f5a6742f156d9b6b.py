raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from pathlib import Path
import sys
w = Path(_ptp_config.value('input_36d818ce84'))
sys.path.insert(0, str(w / 'scripts'))
import prepare_font_reselection as p
p.OUT = w / 'preview/reselection_20261206_final'
p.REPORT = w / 'reports/font_reselection_v3.json'
p.OUT.mkdir(exist_ok=True)
p.CANDIDATES = [('A', 'IBM Plex Sans SC Regular（同系列补3字）', p.NEW / 'IBMPlexSansSC/derived/KamigamiFontPreviewA-Regular.ttf'), p.CANDIDATES[1], p.CANDIDATES[2]]
p.SYMBOLS += '♪長馬'
p.main()
