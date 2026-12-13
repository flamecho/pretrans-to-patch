from __future__ import annotations
import argparse
import hashlib
import json
import math
import sys
from collections import Counter, OrderedDict
from pathlib import Path
import numpy as np
import UnityPy
from PIL import Image, ImageFont
from scipy.ndimage import distance_transform_edt
from fontTools.ttLib import TTFont
DEFAULT_BOLD_PREVIEW_PX = 0.5
DEFAULT_PREVIEW_CELL_PX = 92
DEFAULT_ATLAS_POINT_SIZE = 60
SUPERSAMPLE = 4
SWITCH_PLATFORM = 38
UNITY_ALPHA8 = 1

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def switch_alpha8_encode(top_down_alpha: bytes, texture: dict, expected_size: int) -> bytes:
    """Encode a proven Switch single-mip Alpha8 texture in Tegra block-linear order."""
    if int(texture.get('m_TextureFormat', -1)) != UNITY_ALPHA8:
        raise ValueError('expected Unity Alpha8')
    if not texture.get('m_IsPreProcessed') or int(texture.get('m_MipCount', 0)) != 1:
        raise ValueError('expected one preprocessed mip')
    if int(texture.get('m_ImageCount', 1)) != 1 or int(texture.get('m_TextureDimension', 2)) != 2:
        raise ValueError('expected a single 2D texture')
    blob = bytes(texture.get('m_PlatformBlob') or ())
    if len(blob) < 12:
        raise ValueError('Switch platform blob is missing')
    exponent = int.from_bytes(blob[8:12], 'little')
    if not 1 <= exponent <= 5:
        raise ValueError(f'unsupported GOB height exponent {exponent}')
    gobs_per_block = 1 << exponent
    width = int(texture['m_Width'])
    height = int(texture['m_Height'])
    if width <= 0 or height <= 0 or width % 64 or height % (8 * gobs_per_block):
        raise ValueError('unsupported Switch Alpha8 dimensions')
    if len(top_down_alpha) != width * height or expected_size != width * height:
        raise ValueError('unexpected Alpha8 payload length')
    y = np.arange(height, dtype=np.uint32)
    x = np.arange(0, width, 16, dtype=np.uint32)
    row = y // (8 * gobs_per_block) * (8 * gobs_per_block * width)
    row += y % (8 * gobs_per_block) // 8 * 512
    row += y % 8 // 2 * 64 + y % 2 * 16
    column = x // 64 * (8 * gobs_per_block * 64)
    column += x % 64 // 32 * 256 + x % 32 // 16 * 32
    starts = row[:, None] + column[None, :]
    source = np.frombuffer(top_down_alpha, dtype=np.uint8).reshape(height, width)
    native = np.empty(expected_size, dtype=np.uint8)
    reversed_rows = (height - 1 - y)[:, None]
    for byte_in_tile in range(16):
        native[starts + byte_in_tile] = source[reversed_rows, x[None, :] + byte_in_tile]
    return native.tobytes()

def switch_alpha8_decode(native_data: bytes, texture: dict) -> bytes:
    """Independent address-form decoder for the same Switch Alpha8 contract."""
    if int(texture.get('m_TextureFormat', -1)) != UNITY_ALPHA8:
        raise ValueError('expected Unity Alpha8')
    if not texture.get('m_IsPreProcessed') or int(texture.get('m_MipCount', 0)) != 1:
        raise ValueError('expected one preprocessed mip')
    if int(texture.get('m_ImageCount', 1)) != 1 or int(texture.get('m_TextureDimension', 2)) != 2:
        raise ValueError('expected a single 2D texture')
    blob = bytes(texture.get('m_PlatformBlob') or ())
    if len(blob) < 12:
        raise ValueError('Switch platform blob is missing')
    exponent = int.from_bytes(blob[8:12], 'little')
    if not 1 <= exponent <= 5:
        raise ValueError(f'unsupported GOB height exponent {exponent}')
    block_height = 8 << exponent
    width = int(texture['m_Width'])
    height = int(texture['m_Height'])
    if min(width, height) <= 0 or width % 64 or height % block_height or (len(native_data) != width * height):
        raise ValueError('unexpected Switch Alpha8 payload geometry')
    y = np.arange(height, dtype=np.uint32)
    x = np.arange(0, width, 16, dtype=np.uint32)
    row = y // block_height * (block_height * width)
    row += y % block_height // 8 * 512
    row += y % 8 // 2 * 64 + y % 2 * 16
    column = x // 64 * (block_height * 64)
    column += x % 64 // 32 * 256 + x % 32 // 16 * 32
    starts = row[:, None] + column[None, :]
    native = np.frombuffer(native_data, dtype=np.uint8)
    result = np.empty((height, width), dtype=np.uint8)
    reversed_rows = (height - 1 - y)[:, None]
    for byte_in_tile in range(16):
        result[reversed_rows, x[None, :] + byte_in_tile] = native[starts + byte_in_tile]
    return result.tobytes()

def _font(font_path: Path, size: int, cache: OrderedDict[int, ImageFont.FreeTypeFont]):
    if size in cache:
        cache.move_to_end(size)
        return cache[size]
    cache[size] = ImageFont.truetype(str(font_path), size=size)
    if len(cache) > 32:
        cache.popitem(last=False)
    return cache[size]

def render_fit_mask(font_path: Path, font_cache: dict[int, ImageFont.FreeTypeFont], char: str, width: int, height: int, bearing_x: float, bearing_y: float, supersample: int, bold_px: float) -> tuple[Image.Image | None, dict]:
    """Rasterize on the existing glyph cell and keep its approved baseline record."""
    target_w = width * supersample
    target_h = height * supersample
    guard = math.ceil(bold_px * supersample) + 2
    size = DEFAULT_ATLAS_POINT_SIZE * supersample
    attempts = 0
    final = None
    last_bbox = None
    dx = dy = 0
    while size >= 8 and attempts < 32:
        attempts += 1
        font = _font(font_path, size, font_cache)
        core, offset = font.getmask2(char, mode='L', anchor='ls')
        mask = Image.frombytes('L', core.size, bytes(core))
        bbox = mask.getbbox()
        if bbox is None:
            return (None, {'attempts': attempts, 'size': size, 'blank': True})
        origin_x = round(bearing_x * supersample) + offset[0]
        origin_y = round(bearing_y * supersample) + offset[1]
        ink = (origin_x + bbox[0], origin_y + bbox[1], origin_x + bbox[2], origin_y + bbox[3])
        width_px = ink[2] - ink[0]
        height_px = ink[3] - ink[1]
        if width_px > target_w - 2 * guard or height_px > target_h - 2 * guard:
            fit = min(1.0, (target_w - 2 * guard) / max(1, width_px), (target_h - 2 * guard) / max(1, height_px))
            next_size = max(8, math.floor(size * fit * 0.99))
            if next_size >= size:
                next_size = size - 1
            size = next_size
            continue
        min_dx = guard - ink[0]
        max_dx = target_w - guard - ink[2]
        min_dy = guard - ink[1]
        max_dy = target_h - guard - ink[3]
        if min_dx > max_dx or min_dy > max_dy:
            if size <= 8:
                return (None, {'attempts': attempts, 'size': size, 'blank': False, 'error': 'glyph outline cannot fit its cell at the minimum raster size'})
            fit = min(0.98, (target_w - 2 * guard) / max(1, width_px), (target_h - 2 * guard) / max(1, height_px))
            next_size = max(8, math.floor(size * fit * 0.99))
            if next_size >= size:
                next_size = size - 1
            size = next_size
            continue
        dx = max(min_dx, min(0, max_dx))
        dy = max(min_dy, min(0, max_dy))
        cell = Image.new('L', (target_w, target_h), 0)
        cell.paste(mask, (origin_x + dx, origin_y + dy))
        final = cell
        last_bbox = ink
        break
    if final is None:
        return (None, {'attempts': attempts, 'size': size, 'blank': True, 'error': f'unable to fit glyph into its existing cell within {attempts} raster attempts'})
    return (final, {'attempts': attempts, 'size': size, 'scale': size / (DEFAULT_ATLAS_POINT_SIZE * supersample), 'bbox': last_bbox, 'shift_px': [dx / supersample, dy / supersample], 'blank': False})

def sdf8(mask: Image.Image, spread: float, bold_px: float) -> Image.Image:
    coverage = np.asarray(mask, dtype=np.uint8)
    inside = coverage >= 128
    outside = ~inside
    distance_inside = distance_transform_edt(inside)
    distance_outside = distance_transform_edt(outside)
    signed_distance = np.where(inside, distance_inside - 0.5, -(distance_outside - 0.5))
    antialiased = (coverage > 0) & (coverage < 255)
    signed_distance[antialiased] = coverage[antialiased].astype(np.float32) / 255.0 - 0.5
    signed_distance += bold_px
    alpha = np.clip(np.rint(128.0 + signed_distance * (127.0 / spread)), 0, 255).astype(np.uint8)
    return Image.fromarray(alpha, mode='L')

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--font', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--bold-preview-px', type=float, default=DEFAULT_BOLD_PREVIEW_PX)
    parser.add_argument('--preview-cell-px', type=int, default=DEFAULT_PREVIEW_CELL_PX)
    args = parser.parse_args()
    if not args.bundle.is_file() or not args.font.is_file():
        raise FileNotFoundError('input Unity bundle or font file does not exist')
    if args.bold_preview_px < 0 or args.preview_cell_px <= 0:
        raise ValueError('invalid preview weight or sample size')
    if args.output.name != args.bundle.name:
        raise ValueError('--output must retain the source bundle filename')
    if args.output.exists():
        raise FileExistsError(args.output)
    tt = TTFont(args.font)
    cmap = set().union(*(set(table.cmap) for table in tt['cmap'].tables))
    env = UnityPy.load(str(args.bundle))
    objects = {obj.path_id: obj for obj in env.objects}
    fonts = [obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and (obj.peek_name() or '').endswith(' SDF')]
    if len(fonts) != 4:
        raise ValueError(f'expected four TMP SDF assets; found {len(fonts)}')
    trees = {obj.path_id: obj.read_typetree() for obj in fonts}
    main_obj = next((obj for obj in fonts if (obj.peek_name() or '') == 'FOT-TsukuBMinPr6-D SDF'))
    main_tree = trees[main_obj.path_id]
    if len(main_tree['m_CharacterTable']) != 10572 or len(main_tree['m_GlyphTable']) != 10572:
        raise ValueError('unexpected patch glyph-table counts')
    if any((tree['m_CharacterTable'] != main_tree['m_CharacterTable'] for tree in trees.values())):
        raise ValueError('TMP assets do not share identical character tables')
    if any((tree['m_GlyphTable'] != main_tree['m_GlyphTable'] for tree in trees.values())):
        raise ValueError('TMP assets do not share identical glyph tables')
    atlas_refs = {(entry['m_FileID'], entry['m_PathID']) for tree in trees.values() for entry in tree['m_AtlasTextures']}
    if len(atlas_refs) != 1:
        raise ValueError('the four fonts no longer share exactly one atlas')
    missing = sorted({entry['m_Unicode'] for entry in main_tree['m_CharacterTable']} - cmap)
    if missing:
        raise ValueError(f'selected font lacks {len(missing)} code points')
    atlas_path_id = next(iter(atlas_refs))[1]
    atlas_obj = objects[atlas_path_id]
    atlas = atlas_obj.read()
    meta = atlas_obj.read_typetree()
    width, height = (int(atlas.m_Width), int(atlas.m_Height))
    if (width, height) != (8192, 8192) or int(atlas.m_TextureFormat) != UNITY_ALPHA8 or int(atlas.object_reader.platform) != SWITCH_PLATFORM:
        raise ValueError('atlas no longer matches the verified Switch Alpha8 contract')
    if int(atlas.m_MipCount) != 1 or not atlas.m_IsPreProcessed:
        raise ValueError('atlas mip/preprocessed state changed')
    if len(atlas.get_image_data()) != width * height:
        raise ValueError('unexpected native atlas stream extent')
    original_decoded = switch_alpha8_decode(atlas.get_image_data(), meta)
    unitypy_decoded = atlas.image.getchannel('A').tobytes()
    if original_decoded != unitypy_decoded:
        raise ValueError('independent atlas readback disagrees with UnityPy')
    primary_material = objects[main_tree['m_Material']['m_PathID']].read_typetree()
    material_floats = dict(primary_material['m_SavedProperties']['m_Floats'])
    spread = float(material_floats['_GradientScale'])
    if spread <= 0:
        raise ValueError('invalid TMP SDF gradient scale')
    bold_px = args.bold_preview_px * DEFAULT_ATLAS_POINT_SIZE / args.preview_cell_px
    atlas_pixels = np.zeros((height, width), dtype=np.uint8)
    occupied = np.zeros((height, width), dtype=np.uint8)
    glyph_by_index = {entry['m_Index']: entry for entry in main_tree['m_GlyphTable']}
    unicode_by_glyph: dict[int, int] = {}
    for entry in main_tree['m_CharacterTable']:
        index = entry['m_GlyphIndex']
        if index in unicode_by_glyph:
            raise ValueError(f'duplicate Unicode mapping for glyph index {index}')
        unicode_by_glyph[index] = entry['m_Unicode']
    if set(unicode_by_glyph) != set(glyph_by_index):
        raise ValueError('character and glyph table indices are not a one-to-one map')
    font_cache: OrderedDict[int, ImageFont.FreeTypeFont] = OrderedDict()
    scale_values = []
    shift_values = []
    repositioned_glyphs = 0
    blank_codepoints = []
    fit_reductions = 0
    max_attempts = 0
    progress_path = args.report.with_name(args.report.stem + '_progress.txt')
    progress_path.parent.mkdir(parents=True, exist_ok=True)
    progress_path.write_text(f'Started font bake for {len(glyph_by_index)} glyph records.\n', encoding='utf-8')
    for position, (glyph_index, glyph) in enumerate(glyph_by_index.items(), start=1):
        rect = glyph['m_GlyphRect']
        x = int(rect['m_X'])
        y = int(rect['m_Y'])
        glyph_w = int(rect['m_Width'])
        glyph_h = int(rect['m_Height'])
        if position <= 8 or position % 250 == 0:
            print(f'Preparing glyph {position}/{len(glyph_by_index)} U+{unicode_by_glyph[glyph_index]:04X}', flush=True)
        if glyph_w == 0 or glyph_h == 0:
            blank_codepoints.append(unicode_by_glyph[glyph_index])
            continue
        if min(x, y) < 0 or x + glyph_w > width or y + glyph_h > height:
            raise ValueError(f'glyph {glyph_index} is outside the atlas')
        top_y = height - y - glyph_h
        if np.any(occupied[top_y:top_y + glyph_h, x:x + glyph_w]):
            raise ValueError(f'glyph {glyph_index} overlaps another atlas rectangle')
        occupied[top_y:top_y + glyph_h, x:x + glyph_w] = 1
        codepoint = unicode_by_glyph[glyph_index]
        char = chr(codepoint)
        metrics = glyph['m_Metrics']
        mask, info = render_fit_mask(args.font, font_cache, char, glyph_w, glyph_h, float(metrics['m_HorizontalBearingX']), float(metrics['m_HorizontalBearingY']), SUPERSAMPLE, bold_px)
        max_attempts = max(max_attempts, info['attempts'])
        if info.get('error'):
            raise ValueError(f"unable to rasterize U+{codepoint:04X}: {info['error']}")
        if mask is None:
            blank_codepoints.append(codepoint)
            continue
        fit_reductions += int(info['scale'] < 0.999)
        scale_values.append(float(info['scale']))
        shift_values.extend((float(item) for item in info['shift_px']))
        repositioned_glyphs += int(any((abs(float(item)) > 1e-08 for item in info['shift_px'])))
        highres_sdf = sdf8(mask, spread * SUPERSAMPLE, bold_px * SUPERSAMPLE)
        glyph_sdf = highres_sdf.resize((glyph_w, glyph_h), Image.Resampling.LANCZOS)
        atlas_pixels[top_y:top_y + glyph_h, x:x + glyph_w] = np.asarray(glyph_sdf, dtype=np.uint8)
        if position % 250 == 0:
            progress = f'Rendered {position}/{len(glyph_by_index)} glyph records'
            print(progress, flush=True)
            with progress_path.open('a', encoding='utf-8') as progress_file:
                progress_file.write(progress + '\n')
    if len(blank_codepoints) != 3:
        raise ValueError('unexpected blank glyph count: ' + ', '.join((f'U+{codepoint:04X}' for codepoint in blank_codepoints)))
    if set(blank_codepoints) != {32, 160, 12288}:
        raise ValueError('only the three space glyphs may be blank; got ' + ', '.join((f'U+{codepoint:04X}' for codepoint in blank_codepoints)))
    pixels = atlas_pixels.tobytes()
    encoded = switch_alpha8_encode(pixels, meta, len(atlas.get_image_data()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output_dir = args.output.parent
    atlas.image_data = encoded
    atlas.m_CompleteImageSize = len(encoded)
    atlas.save()
    env.save(pack='original', out_path=str(output_dir))
    saved_bundle = output_dir / args.bundle.name
    if not saved_bundle.is_file():
        raise FileNotFoundError(f'UnityPy did not write {saved_bundle}')
    verify_env = UnityPy.load(str(saved_bundle))
    verify_objects = {obj.path_id: obj for obj in verify_env.objects}
    verify_atlas = verify_objects[atlas_path_id].read()
    verify_meta = verify_objects[atlas_path_id].read_typetree()
    raw_readback = switch_alpha8_decode(verify_atlas.get_image_data(), verify_meta)
    if raw_readback != pixels:
        raise ValueError('saved Switch atlas differs from the generated alpha plane')
    if verify_atlas.image.getchannel('A').tobytes() != pixels:
        raise ValueError('UnityPy-decoded atlas differs from the generated alpha plane')
    readback_fonts = [obj for obj in verify_env.objects if obj.type.name == 'MonoBehaviour' and (obj.peek_name() or '').endswith(' SDF')]
    if len(readback_fonts) != 4:
        raise ValueError('font assets changed during save')
    for obj in readback_fonts:
        after = obj.read_typetree()
        before = trees[obj.path_id]
        for key in ('m_CharacterTable', 'm_GlyphTable', 'm_AtlasWidth', 'm_AtlasHeight', 'm_AtlasPadding', 'm_AtlasRenderMode', 'm_FaceInfo', 'm_Material'):
            if after[key] != before[key]:
                raise ValueError(f'font record changed unexpectedly: {obj.peek_name()} {key}')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {'result': 'ok', 'input_bundle': str(args.bundle), 'output_bundle': str(saved_bundle), 'font_file': str(args.font), 'font_sha256': sha256_bytes(args.font.read_bytes()), 'output_sha256': sha256_bytes(saved_bundle.read_bytes()), 'atlas': {'path_id': atlas_path_id, 'width': width, 'height': height, 'format': int(atlas.m_TextureFormat), 'platform': int(atlas.object_reader.platform), 'mip_count': int(atlas.m_MipCount), 'glyph_count': len(glyph_by_index), 'character_count': len(main_tree['m_CharacterTable']), 'mapped_codepoints_missing_from_font': 0, 'blank_control_codepoints': [f'U+{cp:04X}' for cp in sorted(blank_codepoints)], 'gradient_scale': spread, 'bold_preview_px': args.bold_preview_px, 'preview_cell_px': args.preview_cell_px, 'baked_embolden_px_at_60pt': bold_px, 'raster_scale_min': min(scale_values), 'raster_scale_median': float(np.median(scale_values)), 'raster_scale_max': max(scale_values), 'glyphs_reduced_to_fit': fit_reductions, 'max_raster_attempts': max_attempts, 'glyphs_repositioned_within_cell': repositioned_glyphs, 'max_alignment_shift_px': max((abs(value) for value in shift_values), default=0.0), 'native_roundtrip_sha256': sha256_bytes(raw_readback), 'atlas_alpha_sha256': sha256_bytes(pixels)}, 'materials_preserved': True, 'glyph_records_preserved': True, 'runtime_tested': False}
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    with progress_path.open('a', encoding='utf-8') as progress_file:
        progress_file.write('Complete: output re-read and all font invariants passed.\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
