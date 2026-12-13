"""Independent readback contract for the approved full B-weight font."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
import numpy as np
from native_font import NativeFont
from project_io import WORK, sha

def is_han(char):
    return 13312 <= ord(char) <= 40959 or 63744 <= ord(char) <= 64255

def check_font(data, spec):
    assert spec['revision'] == 'v3_horizontal_weight_B'
    assert spec['approved_option'] == 'B' and sha(data) == spec['font_sha256']
    approval = json.loads((WORK / 'analysis/fontweight_v015/approval.json').read_text(encoding='utf-8'))
    assert sha((WORK / 'analysis/fontweight_v015/approval.json').read_bytes()) == spec['approval_sha256']
    assert approval['selected'] == 'B' and approval['appearance_approved']
    assert approval['approved_sample_font_sha256'] == '1d39c6a782ad652a181fa93a1e093680d8a67514c6d0aa8902da4851cea5ac4b'
    original = NativeFont((WORK / 'build/font/main.bffnt').read_bytes())
    approved = NativeFont(Path(approval['approved_sample_font']).read_bytes())
    final = NativeFont(data)
    assert sha(approved.data) == approval['approved_sample_font_sha256']
    assert sha(original.data) == spec['baseline_font_sha256'] == 'c393bd0ec75253150f928bfc763f900718273875fa8c0a01b9a307908abf385f'
    assert final.cmap == original.cmap == approved.cmap
    assert final.metrics == original.metrics == approved.metrics
    assert len(final.data) == len(original.data)
    start = original.bntx_off + original.pixel_off
    end = start + original.image_size
    assert final.data[:start] == original.data[:start] and final.data[end:] == original.data[end:]
    sample = approval['approved_sample_characters']
    changed_han, preserved_other = (0, 0)
    per_layer = {}
    for c in final.cmap:
        pixels = final.glyph(c)
        if c in sample:
            assert pixels.tobytes() == approved.glyph(c).tobytes(), (c, 'approved B pixels differ')
        if is_han(c):
            box = pixels.getbbox()
            assert box and box[2] <= final.metrics[final.cmap[c]][1], (c, 'font quad clipping', box)
            assert pixels.tobytes() != original.glyph(c).tobytes(), (c, 'Han weight was not updated')
            changed_han += 1
            layer, slot = divmod(final.cmap[c], final.cols * final.rows)
            per_layer.setdefault(layer, []).append(slot)
        else:
            assert pixels.tobytes() == original.glyph(c).tobytes(), (c, 'non-Han pixels changed')
            preserved_other += 1
    for layer in range(final.sheets):
        protected = np.ones((final.tex_h, final.tex_w), dtype=bool)
        for slot in per_layer.get(layer, []):
            y, x = divmod(slot, final.cols)
            x, y = (1 + x * (final.cell_w + 1), 1 + y * (final.cell_h + 1))
            protected[y:y + final.cell_h, x:x + final.cell_w] = False
        assert np.array_equal(np.asarray(final.sheet(layer))[protected], np.asarray(original.sheet(layer))[protected]), layer
    return {'passed': True, 'revision': spec['revision'], 'font_sha256': sha(data), 'approved_sample_glyphs_equal': len(sample), 'updated_han_glyphs': changed_han, 'unchanged_non_han_glyphs': preserved_other, 'all_8288_mappings_and_metrics_equal_to_v014': True, 'non_texture_bytes_exact': True, 'outside_han_cells_pixels_exact': True, 'quad_clipping_errors': [], 'runtime_tested': False}
