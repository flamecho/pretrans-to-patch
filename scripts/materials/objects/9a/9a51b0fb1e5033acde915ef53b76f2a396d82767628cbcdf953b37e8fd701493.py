"""Historical pre-cleanup validation; source fonts/workspace are now recycled.

Do not rerun this snapshot. Its successful results are in 技能工具验证.json;
最终归档核验.py checks the retained archive/package without those inputs.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import sys
import runpy
import json
import hashlib
ROOT = Path(_ptp_config.value('input_f061b74d88'))
WORK = ROOT / _ptp_config.value('input_ea5b2de4e5')
SKILL = Path(_ptp_config.value('input_d181d6784c'))
CLOSE = Path(__file__).parent
sys.path[:0] = [str(SKILL / 'scripts'), str(WORK)]
from _lib.uf_font import read_font, write_font, utf8key
from _lib.indexed_uf_raster import bake_glyph_round
from _lib.indexed_uf import decode_glyph
from audit_font_cmap import audit

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
sys.argv = ['test_indexed_uf_fonts.py', '--font', str(ROOT / 'resources/fonts/source-han-serif/SourceHanSerifSC-SemiBold.otf')]
runpy.run_path(str(SKILL / 'scripts/test_indexed_uf_fonts.py'), run_name='__main__')
reports = []
selected = json.loads((WORK / 'preview_approval_evidence.json').read_text(encoding='utf-8'))['selection']
required = ''.join((r['char'] for r in json.loads((WORK / 'required_characters.json').read_text(encoding='utf-8'))))
for config in selected:
    name = config['file']
    paths = [WORK / 'inputs' / name, WORK / 'inputs/current_fonts' / name, WORK / 'build_v1_0_1/font' / name]
    for path in paths:
        raw = path.read_bytes()
        font = read_font(raw)
        assert write_font(font) == raw
    raw = paths[-1].read_bytes()
    final = read_font(raw)
    palette = [tuple(raw[40 + i * 4:44 + i * 4]) for i in range(16)]
    sample = '天地世界光明永遠約束花宫和叶，。！？“”「」' + 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    for c in sample:
        w, h, pixels = final.glyphs[final.mapping[utf8key(c)]]
        assert bake_glyph_round(c, config['font'], w, h, palette, centering='advance', **config['settings']) == pixels, (name, c)
        assert decode_glyph(raw, c).getbbox()
    result = audit(config['font'], required)
    assert result['missing_count'] == 0, result
    reports.append(dict(file=name, three_native_fonts_roundtrip=True, independent_readback=True, sample_raster_records_identical=len(sample), required_cmap=result, final_font_sha256=digest(paths[-1])))
summary = dict(status='PASS', resource_free_codec_tests=True, native_comparisons=reports, raster_behavior='matches accepted full font natural contours for native Han/punctuation/proportional Latin/digits', no_game_launched=True)
(CLOSE / '技能工具验证.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False, indent=2))
