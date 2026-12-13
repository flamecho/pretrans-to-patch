raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import build_native_font_preview_v2 as renderer
renderer.OUT = renderer.ROOT / 'preview/native_v3'
renderer.FONT_PATHS = {'yozai_medium': renderer.ROOT / 'candidates/yozai-font/Yozai-Medium.ttf', 'chill_bold': Path(_ptp_config.value('input_a784fe1385')), 'yuan_500': renderer.ROOT / 'candidates/975Yuan/LXGW975YuanSC-500W.ttf', 'chill_regular': Path(_ptp_config.value('input_fa526934ee'))}
renderer.LABELS = {'original': ('原版', 'Humming Std E'), 'yozai_medium': ('候选 A', '悠哉字体 Medium'), 'chill_bold': ('候选 B', '寒蝉全圆体 Bold'), 'yuan_500': ('候选 C', '霞鹜 975 圆体 500W')}
if __name__ == '__main__':
    renderer.main()
