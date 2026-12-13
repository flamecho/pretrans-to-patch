"""Measure retained masks and negligible Lanczos fringes, without font writes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from dual_common import *
import UnityPy
from PIL import Image
root = W / 'alpha8'
env = UnityPy.load(str(root / 'preoutline/Media/resources.assets'))
obj = {o.path_id: o for o in env.objects}
font = obj[4384].read_typetree()
tree = obj[10].read_typetree()
assert tree['m_TextureFormat'] == 1
data = bytes(tree['image data'])
if tree['m_StreamData']['size']:
    s = tree['m_StreamData']
    data = (root / 'preoutline/Media/resources.assets.resS').read_bytes()[s['offset']:s['offset'] + s['size']]
atlas = Image.frombytes('L', (tree['m_Width'], tree['m_Height']), data).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
policies = {i: dict(rects=[], pixels_removed=0, alpha_sum_removed=0, max_removed_alpha=0, empty=0) for i in [0, 1, 2, 3, 4, 6, 8]}
for glyph in font['m_CharacterRects']:
    uv = glyph['uv']
    box = (round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height))
    mask = atlas.crop(box).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    for cutoff, record in policies.items():
        mapped = mask.point([0 if v <= cutoff else v for v in range(256)]) if cutoff else mask
        counts = mask.histogram()
        record['pixels_removed'] += sum(counts[1:cutoff + 1])
        record['alpha_sum_removed'] += sum((v * counts[v] for v in range(1, cutoff + 1)))
        bounds = mapped.getbbox()
        if bounds is None:
            record['empty'] += 1
            w = h = 1
        else:
            w = bounds[2] - bounds[0]
            h = bounds[3] - bounds[1]
        record['rects'].append((w, h))
results = {}
for cutoff, record in policies.items():
    shapes = record.pop('rects')
    tests = []
    for guard in [0, 1]:
        for width in [2048, 4096]:
            x = y = row = 0
            for w, h in sorted(shapes, key=lambda s: (-s[1], -s[0])):
                w += guard * 2
                h += guard * 2
                if x + w > width:
                    x = 0
                    y += row
                    row = 0
                x += w
                row = max(row, h)
            tests.append(dict(width=width, height=y + row, guard_inside_each_rect=guard, pixels=width * (y + row), fits_8MiB_original=width == 2048 and y + row <= 4096))
    results[str(cutoff)] = dict(**record, ink_bbox_area=sum((w * h for w, h in shapes)), guarded_area=sum(((w + 2) * (h + 2) for w, h in shapes)), shelf=tests)
save(root / 'alpha8-packing-feasibility.json', results)
save(DOC / 'Alpha8_全字符原版尺寸容量评估.json', results)
for cutoff, record in results.items():
    print('cutoff', cutoff, 'area', record['ink_bbox_area'], 'guarded', record['guarded_area'], 'removed', record['pixels_removed'], '2048h', [(i['guard_inside_each_rect'], i['height']) for i in record['shelf'] if i['width'] == 2048], flush=True)
log('已测量14613个原始填充字形的Alpha8装箱与透明边缘边界；尚未改字库或缩字，正在选择能保持原版8MiB格式/尺寸及可读性的方案。')
