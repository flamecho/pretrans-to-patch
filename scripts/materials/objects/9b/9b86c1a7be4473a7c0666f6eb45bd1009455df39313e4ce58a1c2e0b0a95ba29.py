raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
import build_native_font_preview_v2 as renderer
import build_native_font_preview_v4 as rasterizer
renderer.OUT = renderer.ROOT / 'preview/native_v5'
rasterizer.STROKES['yozai_medium'] = 0.5
renderer.LABELS = {'original': ('原版', 'Humming Std E'), 'yozai_medium': ('候选 A', '悠哉 Medium'), 'yuan_500': ('候选 B', '975 圆体 500W')}
if __name__ == '__main__':
    renderer.raster_candidate = rasterizer.raster_candidate
    renderer.main()
    manifest_path = renderer.OUT / 'preview_manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    for key, stroke in rasterizer.STROKES.items():
        manifest['families'][key].update({'oversampling': 8, 'synthetic_emboldening': stroke, 'stroke_mode': 'FreeType rounded fill expansion, before Alpha8 quantization', 'baked_outline': 0, 'preview_candidate': key in {'yozai_medium', 'yuan_500'}})
    manifest['selected_candidates'] = ['yozai_medium', 'yuan_500']
    manifest['excluded_font_notes'] = {'ChillRoundF': 'All effective current Chinese database glyphs mapped, but native extracted source U+30F4 is unmapped; not included in final approval choices.', 'GenJyuuGothic': '888 effective translated characters are unmapped; not suitable as standalone replacement.', 'ResourceHanRoundedCN': 'Coverage passed for current source/translation; final comparison favors the two candidates shown for closer style choices.'}
    manifest['effect_preview_scope'] = 'Static CPU text-layer offsets from mvUnityTextDeco.CreateText; not an assertion of camera scale or final GPU sampling. Top rows show native 22px glyph alpha enlarged without smoothing.'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
