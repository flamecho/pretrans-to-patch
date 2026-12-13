"""Integration/negative checks for the read-only font helper; no game launch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_acd9fb83ee as _ptp_config
import importlib.util
import json
from pathlib import Path
import sys
SKILL = Path(_ptp_config.value('input_2568448349'))
ROOT = Path(_ptp_config.value('input_17b605a223'))
REPORT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / 'work/makai_temptation_ns_20261207/deps'), str(SKILL / 'dependencies/python/cp313-win_amd64'), str(SKILL / 'dependencies/python/py3-none-any')]
spec = importlib.util.spec_from_file_location('outlineaudit', SKILL / 'scripts/audit_outline_font.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
work = ROOT / 'work/makai_temptation_ns_20261207'
required = json.loads((work / 'final_required_characters.json').read_text('utf8'))['required']
sample = '永夜魔界王子心之物語'
positive = module.audit(work / 'final_font_data/Serif600.otf', required, [18, 30, 32, 42], Path(_ptp_config.value('input_13bf25e3fd')), sample)
assert positive['status'] == 'PASS', positive
(REPORT / 'outline-font-positive.json').write_text(json.dumps(positive, ensure_ascii=False, indent=2), 'utf8')
missing = module.audit(work / 'final_font_data/Serif600.otf', '\U0010ffff\ue000', [32])
assert missing['status'] == 'FAIL' and '\U0010ffff' in missing['missing']
assert '\ue000' in missing['required_characters']
different = module.audit(work / 'final_font_data/Serif600.otf', sample, [32], work / 'final_font_data/Regular.ttf', sample)
assert different['status'] == 'FAIL' and different['sample_comparison']['outline_or_hmtx_mismatches']
try:
    module.audit(work / 'final_font_data/Serif600.otf', ' \n\t', [32])
except ValueError:
    pass
else:
    raise AssertionError('Empty required corpus falsely passed')
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
fb = FontBuilder(1000, isTTF=True)
fb.setupGlyphOrder(['.notdef', 'empty'])
fb.setupCharacterMap({ord('测'): 'empty'})
fb.setupGlyf({n: TTGlyphPen(None).glyph() for n in ['.notdef', 'empty']})
fb.setupHorizontalMetrics({n: (1000, 0) for n in ['.notdef', 'empty']})
fb.setupHorizontalHeader(ascent=800, descent=-200)
fb.setupNameTable({'familyName': 'Synthetic audit', 'styleName': 'Regular'})
fb.setupOS2()
fb.setupPost()
fb.save(REPORT / 'synthetic-empty-font.ttf')
empty = module.audit(REPORT / 'synthetic-empty-font.ttf', '测', [32])
assert empty['status'] == 'FAIL' and empty['empty_outlines'] == ['测'] and (empty['blank_rasters']['32'] == ['测'])
summary = dict(status='PASS', real_cff_required_characters=positive['required_count'], sample_outlines_and_unhinted_rasters_identical=True, missing_codepoint_rejected=True, private_use_not_silently_ignored=True, different_family_rejected=True, empty_required_rejected=True, synthetic_truetype_empty_outline_and_raster_rejected=True)
(REPORT / 'outline-font-helper-tests.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), 'utf8')
print(json.dumps(summary, ensure_ascii=False))
