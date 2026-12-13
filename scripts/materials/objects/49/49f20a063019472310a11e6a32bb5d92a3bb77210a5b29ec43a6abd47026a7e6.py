raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from production_common import *
from collections import Counter
import time
import unicodedata
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from fontTools.ttLib import TTFont
from bws_ffu_font import read_uf, write_uf, utf8key
from _lib.indexed_uf import decode_glyph
from native_raster import bake_glyph, get_font
approval = json.loads((ROOT / 'preview_approval_evidence.json').read_text(encoding='utf-8'))
required = {e['char'] for e in json.loads((ROOT / 'required_characters.json').read_text(encoding='utf-8'))}
output_dir = BUILD / 'font'
output_dir.mkdir(exist_ok=True)
report = []
last_record = time.monotonic()

def key_char(key):
    char = key.to_bytes(max(1, (key.bit_length() + 7) // 8), 'big').decode('utf-8')
    assert len(char) == 1
    return char

def bake_proportional(char, path, width, height, palette, settings):
    """Keep font bearing/common baseline; center advance, never recenter ink."""
    scale, pad = (4, 8)
    font = get_font(str(path), round(settings['raster_size'] * scale))
    advance = font.getlength(char) / scale
    if abs(advance - settings['raster_size']) < 0.05:
        return bake_glyph(char, path, width, height, palette, **settings)
    fill = Image.new('L', ((width + 2 * pad) * scale, (height + 2 * pad) * scale))
    edge = Image.new('L', fill.size)
    x = (pad + (width - advance) / 2) * scale
    y = (pad + settings['baseline']) * scale
    ImageDraw.Draw(fill).text((x, y), char, font=font, anchor='ls', fill=255, stroke_width=round(settings['embolden'] * scale), stroke_fill=255)
    ImageDraw.Draw(edge).text((x, y), char, font=font, anchor='ls', fill=255, stroke_width=round((settings['embolden'] + settings['outline']) * scale), stroke_fill=255)
    if settings['edge_softness']:
        edge = edge.filter(ImageFilter.GaussianBlur(settings['edge_softness'] * scale))
    box = (pad * scale, pad * scale, (pad + width) * scale, (pad + height) * scale)
    outside = np.array(edge)
    outside[box[1]:box[3], box[0]:box[2]] = 0
    if outside.max() >= 32:
        yy, xx = np.where(np.asarray(edge) >= 32)
        bounds = (xx.min() / scale - pad, yy.min() / scale - pad, (xx.max() + 1) / scale - pad, (yy.max() + 1) / scale - pad)
        raise ValueError('glyph ink would clip', bounds)
    a = np.asarray(fill.crop(box).resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32) / 255
    b = np.asarray(edge.crop(box).resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32) / 255
    outer = np.clip(b - a, 0, 1) * settings['outline_alpha'] / 255
    alpha = a + outer
    lum = a + outer * settings['outline_gray'] / 255
    wanted = np.stack([lum, alpha], axis=-1)
    pal = np.asarray(palette, dtype=np.float32) / 255
    colors = np.stack([pal[:, 0] * pal[:, 3], pal[:, 3]], axis=-1)
    costs = ((wanted[:, :, None, :] - colors[None, None, :, :]) ** 2).sum(axis=-1)
    indices = np.argmin(costs, axis=2).astype(np.uint8)
    transparent = next((i for i, c in enumerate(palette) if c[3] == 0))
    indices[alpha < 0.025] = transparent
    stride = (width + 7) // 8 * 8
    pixels = np.full((height, stride), transparent, dtype=np.uint8)
    pixels[:, :width] = indices
    return (pixels[:, ::2] << 4 | pixels[:, 1::2]).tobytes()
for selected in approval['selection']:
    name = selected['file']
    source = (ROOT / 'inputs' / name).read_bytes()
    current_bytes = (ROOT / 'inputs/current_fonts' / name).read_bytes()
    assert digest(source) == selected['source_original_sha256']
    assert digest(current_bytes) == selected['input_current_sha256']
    assert file_digest(selected['font']) == selected['font_sha256']
    original = read_uf(source)
    current = read_uf(current_bytes)
    assert write_uf(original) == source and write_uf(current) == current_bytes
    modified = read_uf(current_bytes)
    with TTFont(selected['font']) as ttf:
        cmap = ttf.getBestCmap()
    palette = [tuple(source[40 + 4 * i:44 + 4 * i]) for i in range(16)]
    default_width = 39 if name.startswith('adv') else 27
    default_height = 50 if name.startswith('adv') else 39
    exceptions = []
    changed = 0
    widths = Counter()
    failures = []
    for j, (key, index) in enumerate(modified.mapping.items()):
        char = key_char(key)
        original_index = original.mapping.get(key)
        old_native = original.glyphs[original_index] if original_index is not None else None
        w, h, _ = old_native or (default_width, default_height, b'')
        if ord(char) < 32 or unicodedata.category(char).startswith('C') or ord(char) not in cmap or (cmap.get(ord(char)) == '.notdef'):
            assert old_native is not None, (name, char, 'unsupported added glyph')
            modified.glyphs[index] = old_native
            exceptions.append(dict(char=char, codepoint=f'U+{ord(char):04X}', action='retain_verified_original_glyph', required=char in required, reason='source-only symbol/control absent from selected cmap'))
        elif char.isspace():
            modified.glyphs[index] = (w, h, bytes((w + 7) // 8 * 4 * h))
            changed += 1
        else:
            initial_width = w
            initial_height = h
            while True:
                try:
                    packed = bake_proportional(char, selected['font'], w, h, palette, selected['settings'])
                    break
                except ValueError as exc:
                    bounds = exc.args[1] if len(exc.args) > 1 else None
                    if bounds is not None and bounds[1] >= 0 and (bounds[3] > h) and (h < initial_height + 12):
                        h = math.ceil(bounds[3])
                        continue
                    if w >= initial_width + 16 or (bounds is not None and bounds[1] < 0):
                        failures.append(dict(char=char, codepoint=f'U+{ord(char):04X}', width=w, height=h, error=str(exc)))
                        packed = None
                        break
                    w += 1
            if packed is None:
                continue
            assert any(packed), (name, char, 'blank glyph')
            modified.glyphs[index] = (w, h, packed)
            changed += 1
            if w != initial_width or h != initial_height:
                exceptions.append(dict(char=char, codepoint=f'U+{ord(char):04X}', action='extend_bitmap_without_scaling', original_width=initial_width, width=w, original_height=initial_height, height=h, required=char in required))
        widths[modified.glyphs[index][:2]] += 1
        if j % 1000 == 0:
            print(name, j, len(modified.glyphs), flush=True)
        if time.monotonic() - last_record > 120:
            record(f'完整字库制作中：{name} {j + 1}/{len(modified.glyphs)}；使用已确认字重/描边与共同基线。仅在自然笔画将被裁切时增加位图存储宽，未缩放字形或改动字号。')
            last_record = time.monotonic()
    save_json(BUILD / (name + '_exceptions.json'), dict(exceptions=exceptions, failures=failures))
    if failures:
        print('FAILURES', name, failures[:25], len(failures), flush=True)
        raise RuntimeError(f'{name}: {len(failures)} glyphs fail natural-cell checks')
    candidate = write_uf(modified)
    target = output_dir / name
    target.write_bytes(candidate)
    reread = read_uf(target.read_bytes())
    assert write_uf(reread) == candidate
    assert reread.mapping == current.mapping
    assert reread.header[:16] == current.header[:16]
    assert reread.prefix == current.prefix and reread.footer == current.footer
    assert len(reread.glyphs) == len(current.glyphs) < 65536
    preview = read_uf(Path(selected['sample_ffu']).read_bytes())
    for char in approval['sample']:
        key = utf8key(char)
        assert reread.glyphs[reread.mapping[key]] == preview.glyphs[preview.mapping[key]], (name, char, 'preview differs')
    blanks = []
    for char in required:
        image = decode_glyph(candidate, char)
        if not char.isspace() and image.getbbox() is None:
            blanks.append(char)
    assert not blanks, (name, blanks)
    row = dict(file=name, family=selected['family'], font=selected['font'], font_sha256=selected['font_sha256'], settings=selected['settings'], glyph_count=len(reread.glyphs), replaced=changed, required_characters=len(required), required_blank=0, required_missing=0, exceptions_file=str(BUILD / (name + '_exceptions.json')), retained_original=sum((e['action'] == 'retain_verified_original_glyph' for e in exceptions)), extended=sum((e['action'] == 'extend_bitmap_without_scaling' for e in exceptions)), widths=[dict(width=w, height=h, count=n) for (w, h), n in sorted(widths.items())], source_index_and_native_metrics_preserved=True, preview_glyphs_identical=True, independent_required_readback=True, sha256=digest(candidate), bytes=len(candidate), runtime_tested=False)
    report.append(row)
    save_json(BUILD / 'font_build_report.json', report)
    record(f'{name}已完成：{len(reread.glyphs)}字形；{len(required)}个所需字符独立回读，无缺字/空白字。十字预览与完整字库逐字节一致，原查字映射、标称参数、色表与尾部保持。')
