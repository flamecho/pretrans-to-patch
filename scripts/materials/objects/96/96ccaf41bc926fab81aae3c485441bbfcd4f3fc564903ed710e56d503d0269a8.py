"""Durable handoff of the font approval stage and unresolved full-font gates."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress
font_path = WORK.parent / 'resources/fonts/GrimmDC_PC_candidates_20261206/source-han-sans/SourceHanSansSC-Regular.otf'
font = TTFont(font_path)
cmap = font.getBestCmap()
glyphs = font.getGlyphSet()
required = (REPORT / 'font-required-repertoire-preview-stage.txt').read_text(encoding='utf8')
outside = []
limits = [10000, 10000, -10000, -10000]
for char in required:
    pen = BoundsPen(glyphs)
    glyphs[cmap[ord(char)]].draw(pen)
    if not pen.bounds:
        continue
    xmin, ymin, xmax, ymax = pen.bounds
    if ymin < -120 or ymax > 880:
        outside.append({'character': char, 'unicode': f'U+{ord(char):04X}', 'outline_bounds': pen.bounds})
save(REPORT / 'full-font-clipping-preflight.json', {'meaning': 'Outline geometry preflight, not a missing-cmap result or final pixel-clipping verdict', 'sample_metrics': {'ascent': 880, 'descent': 120, 'em': 1000}, 'outside_sample_vertical_metric_bounds': outside, 'next_gate': 'Trace body line pitch/bitmap bounds and extend native transparent storage if supported; preserve nominal size/baseline/advance. No per-glyph shrink.', 'full_font_built': False, 'font_preview_approved': False})
report = _ptp_config.value('text_data_5d7a80b672')
(REPORT / '字体预览与阶段状态.md').write_text(report, encoding='utf8')
save(REPORT / 'current-stage.json', {'stage': 'awaiting_user_font_preview_approval', 'font_preview_approved': False, 'patch_built': False, 'runtime_tested': False, 'game_launched': False, 'selected_candidate': 'Source Han Sans SC Regular400', 'preview_image': str(REPORT / 'GrimmDC_PC_字体十字对比_v2.png'), 'full_font_vertical_bounds_pending': outside, 'next_actions': ['Wait for actual preview approval', 'Review native text candidates and all system surfaces', 'Resolve native full-font storage bounds', 'Freeze wording and measure layout', 'Build and independently verify native PC patch']})
progress(_ptp_config.value('text_data_e1e746e8dc'))
print(json.dumps({'report': str(REPORT / '字体预览与阶段状态.md'), 'outline_preflight_pending': outside}, ensure_ascii=False, indent=2))
