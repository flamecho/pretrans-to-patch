"""Measure exact retained glyph requirements; do not alter font resources."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from dual_common import *
import UnityPy
from PIL import Image
out = {}
for key, font_id in [('main_v022', 4384), ('fan_v020', 5670)]:
    env = UnityPy.load(str(W / key / 'Media/resources.assets'))
    objects = {o.path_id: o for o in env.objects}
    font = objects[font_id].read_typetree()
    tree = objects[10].read_typetree()
    atlas = raw_rgba(tree, (W / key / 'Media/resources.assets.resS').read_bytes())
    r, g, b, a = atlas.split()
    assert r.tobytes() == g.tobytes() == b.tobytes()
    colors = Image.merge('LA', (r, a)).getcolors(maxcolors=65536)
    assert colors is not None
    alpha_to_gray = {}
    for count, (gray, alpha) in colors:
        alpha_to_gray.setdefault(alpha, set()).add(gray)
    rectangles = []
    hashes = set()
    all_area = 0
    unique_area = 0
    padded_area = 0
    rect_bounds = [4096, 4096, 0, 0]
    for glyph in font['m_CharacterRects']:
        uv = glyph['uv']
        box = (round(uv['x'] * 4096), round((1 - uv['y']) * 4096), round((uv['x'] + uv['width']) * 4096), round((1 - uv['y'] - uv['height']) * 4096))
        pixels = atlas.crop(box)
        w, h = pixels.size
        all_area += w * h
        marker = (w, h, sha(pixels.tobytes()))
        if marker in hashes:
            continue
        hashes.add(marker)
        rectangles.append((w, h))
        unique_area += w * h
        padded_area += (w + 2) * (h + 2)
        rect_bounds = [min(rect_bounds[0], box[0]), min(rect_bounds[1], box[1]), max(rect_bounds[2], box[2]), max(rect_bounds[3], box[3])]
    shelf = []
    for width in [2048, 3072, 4096]:
        x, y, row = (1, 1, 0)
        for w, h in sorted(rectangles, key=lambda s: (-s[1], -s[0])):
            if x + w + 1 > width:
                x = 1
                y += row + 2
                row = 0
            x += w + 2
            row = max(row, h)
        shelf.append(dict(width=width, required_height=y + row + 1, exact_pixels=width * (y + row + 1), native_geometry_support_proven=False))
    out[key] = dict(glyphs=len(font['m_CharacterRects']), unique_rectangles=len(hashes), actual_unique_luminance_alpha_pairs=len(colors), alpha_values_with_multiple_gray_values=sum((len(v) > 1 for v in alpha_to_gray.values())), opaque_pixel_gray_values=sorted(alpha_to_gray.get(255, set())), alpha8_cannot_preserve_existing_baked_rgba_with_current_shader=any((len(v) > 1 for v in alpha_to_gray.values())), mapped_rect_bounds=rect_bounds, visible_alpha_bounds=list(a.getbbox()), full_rectangle_area=all_area, unique_rectangle_area=unique_area, padded_unique_rectangle_area=padded_area, original_8MiB_alpha8_pixel_capacity=8388608, original_budget_is_not_current_budget=True, possible_palette8_exactly_encodes_all_pairs=len(colors) <= 256, palette8_requires_separate_proven_native_palette_allocation_binding_and_loader=True, palette8_not_implemented_or_runtime_verified=True, measured_simple_shelf_packing=shelf, runtime_tested=False)
    print(key, json.dumps(out[key], ensure_ascii=False, indent=2), flush=True)
assert out['main_v022']['actual_unique_luminance_alpha_pairs'] == out['fan_v020']['actual_unique_luminance_alpha_pairs']
save(DOC / '双作字库预算与进一步压缩边界.json', out)
log(_ptp_config.value('text_data_045ccb586d'))
