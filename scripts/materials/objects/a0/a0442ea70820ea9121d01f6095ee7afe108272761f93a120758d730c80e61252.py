from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
SKILL_LIB = Path(_ptp_config.value('input_f34a12f104'))
sys.path.insert(0, str(SKILL_LIB))
import uf_font
WORK = Path(_ptp_config.value('input_0e00810f46'))
LAYOUT = WORK / 'layout_v107'
BASE_FONT_DIR = WORK / 'unpacked' / 'base_system' / 'WINDOW' / 'FONT'
CURRENT_FONT_DIR = WORK / 'unpacked' / 'patched_system' / 'WINDOW' / 'FONT'
OUTPUT_FONT_DIR = LAYOUT / 'build' / 'patched_system' / 'WINDOW' / 'FONT'
MASKS_PATH = LAYOUT / 'preview' / 'font_build_masks.json'
PREVIEW_PATH = LAYOUT / 'preview' / 'Sullyland_10glyph_font_style_preview.json'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def color_palette(font: uf_font.Font) -> np.ndarray:
    colors = np.asarray([tuple(font.prefix[8 + index * 4:12 + index * 4]) for index in range(16)], dtype=np.float32)
    if colors.shape != (16, 4):
        raise ValueError('FFU palette does not contain sixteen BGRA colors')
    return colors[:, [2, 1, 0, 3]]

def transparent_index(palette_rgba: np.ndarray) -> int:
    candidates = [index for index, (_, _, _, alpha) in enumerate(palette_rgba) if int(alpha) == 0]
    if len(candidates) != 1:
        raise ValueError(f'Expected one transparent palette index, got {candidates}')
    return candidates[0]

def disk_dilate(mask: np.ndarray, radius: float) -> np.ndarray:
    result = np.zeros_like(mask)
    bound = int(np.ceil(radius))
    height, width = mask.shape
    for dy in range(-bound, bound + 1):
        for dx in range(-bound, bound + 1):
            if dx * dx + dy * dy > radius * radius:
                continue
            src_y0 = max(0, -dy)
            src_y1 = min(height, height - dy)
            src_x0 = max(0, -dx)
            src_x1 = min(width, width - dx)
            dst_y0 = max(0, dy)
            dst_y1 = min(height, height + dy)
            dst_x0 = max(0, dx)
            dst_x1 = min(width, width + dx)
            np.maximum(result[dst_y0:dst_y1, dst_x0:dst_x1], mask[src_y0:src_y1, src_x0:src_x1], out=result[dst_y0:dst_y1, dst_x0:dst_x1])
    return result

def rgba_for_dialogue(mask: np.ndarray, outline_radius: float) -> np.ndarray:
    fill = mask.astype(np.float32)
    expanded = disk_dilate(mask, outline_radius).astype(np.float32)
    outer = np.maximum(expanded - fill, 0.0)
    outer_fraction = 1.0 - fill / 255.0
    alpha = fill + np.rint(outer * outer_fraction)
    fill_rgb = np.full((*mask.shape, 3), 255.0, dtype=np.float32)
    outline_rgb = np.zeros((*mask.shape, 3), dtype=np.float32)
    rgb = np.zeros_like(fill_rgb)
    visible = alpha > 0
    numerator = fill_rgb * fill[..., None] + outline_rgb * (outer * outer_fraction)[..., None]
    rgb[visible] = numerator[visible] / alpha[visible, None]
    rgba = np.concatenate((rgb, alpha[..., None]), axis=-1)
    return np.clip(np.rint(rgba), 0, 255).astype(np.uint8)

def quantize_rgba(rgba: np.ndarray, palette_rgba: np.ndarray, transparent: int) -> np.ndarray:
    wanted_alpha = rgba[..., 3].astype(np.float32) / 255.0
    wanted_rgb = rgba[..., :3].astype(np.float32) / 255.0
    wanted = np.concatenate((wanted_rgb * wanted_alpha[..., None], wanted_alpha[..., None]), axis=-1)
    palette = palette_rgba.astype(np.float32) / 255.0
    candidates = np.concatenate((palette[:, :3] * palette[:, 3:4], palette[:, 3:4]), axis=1)
    distances = ((wanted[..., None, :] - candidates[None, None, :, :]) ** 2).sum(axis=-1)
    indices = np.argmin(distances, axis=-1).astype(np.uint8)
    indices[rgba[..., 3] == 0] = transparent
    return indices

def quantize_coverage(coverage: np.ndarray, palette_rgba: np.ndarray, transparent: int) -> np.ndarray:
    alpha = coverage.astype(np.float32) / 255.0
    wanted = np.stack((alpha, alpha), axis=-1)
    palette_alpha = palette_rgba[:, 3:4].astype(np.float32) / 255.0
    palette_luminance = palette_rgba[:, :3].astype(np.float32).max(axis=1, keepdims=True) / 255.0
    candidates = np.concatenate((palette_luminance * palette_alpha, palette_alpha), axis=1)
    distances = ((wanted[..., None, :] - candidates[None, None, :, :]) ** 2).sum(axis=-1)
    indices = np.argmin(distances, axis=-1).astype(np.uint8)
    indices[coverage == 0] = transparent
    return indices

def pack_indices(indices: np.ndarray, transparent: int) -> bytes:
    height, width = indices.shape
    stride = (width + 7) // 8 * 8
    padded = np.full((height, stride), transparent, dtype=np.uint8)
    padded[:, :width] = indices
    packed = padded[:, 0::2] << 4 | padded[:, 1::2]
    return packed.tobytes()

def read_mask_record(raw: bytes, record: dict[str, object], expected_file: str) -> tuple[str, int, int, bytes]:
    character = str(record['character'])
    codepoint = ord(character)
    if codepoint != int(record['codepoint']):
        raise AssertionError(f'Codepoint mismatch for {character!r}')
    width = int(record['width'])
    height = int(record['height'])
    offset = int(record['offset'])
    length = int(record['length'])
    if length != width * height or offset < 0 or offset + length > len(raw):
        raise ValueError(f'Invalid raw mask extent for {expected_file} U+{codepoint:04X}')
    mask = raw[offset:offset + length]
    if sha256(mask) != record['coverage_sha256']:
        raise ValueError(f'Raw mask hash mismatch for {expected_file} U+{codepoint:04X}')
    return (character, width, height, mask)

def verify_preview_samples(preview: dict[str, object], font_name: str, records_by_char: dict[str, dict]) -> int:
    samples = 0
    for style in preview['styles']:
        for group in style['font_groups']:
            if group['source'] != font_name:
                continue
            for sample in group['samples']:
                character = sample['character']
                if character not in records_by_char:
                    raise AssertionError(f'Approved sample absent from bake: {character!r}')
                if sample['candidate_mask_sha256'] != records_by_char[character]['coverage_sha256']:
                    raise AssertionError(f'Approved preview mask differs from full bake for {font_name} {character}')
                samples += 1
    if samples != 20:
        raise AssertionError(f'Expected 20 approved samples for {font_name}, got {samples}')
    return samples

def main() -> None:
    if not MASKS_PATH.is_file():
        raise FileNotFoundError(MASKS_PATH)
    mask_manifest = json.loads(MASKS_PATH.read_text(encoding='utf-8-sig'))
    preview = json.loads(PREVIEW_PATH.read_text(encoding='utf-8-sig'))
    OUTPUT_FONT_DIR.mkdir(parents=True, exist_ok=True)
    report: dict[str, object] = {'fonts': {}, 'fallbacks': []}
    for font_record in mask_manifest['records']:
        name = font_record['font']
        source_path = BASE_FONT_DIR / name
        current_path = CURRENT_FONT_DIR / name
        source_bytes = source_path.read_bytes()
        original = uf_font.read_font(source_bytes)
        if uf_font.write_font(original) != source_bytes:
            raise AssertionError(f'Source FFU does not round-trip exactly: {name}')
        if sha256(source_bytes) != next((item['sha256'] for item in mask_manifest['source_fonts'] if item['file'] == name)):
            raise AssertionError(f'Preview source font changed since approval: {name}')
        current = uf_font.read_font(current_path.read_bytes())
        output = uf_font.Font(original.header, original.prefix, original.footer, list(original.glyphs), dict(original.mapping))
        palette_rgba = color_palette(original)
        transparent = transparent_index(palette_rgba)
        raw_path = WORK / mask_manifest['raw_files'][name]
        raw = raw_path.read_bytes()
        records_by_char: dict[str, dict] = {}
        replaced = added = 0
        outline_width = float(next((item for item in mask_manifest['source_fonts'] if item['file'] == name))['outline_width_native_px'])
        for record in font_record['masks']:
            character, width, height, mask_bytes = read_mask_record(raw, record, name)
            code = uf_font.utf8key(character)
            expected_dims = (width, height)
            mask = np.frombuffer(mask_bytes, dtype=np.uint8).reshape(height, width)
            if name == 'sysfont.ffu':
                indices = quantize_coverage(mask, palette_rgba, transparent)
            else:
                indices = quantize_rgba(rgba_for_dialogue(mask, outline_width), palette_rgba, transparent)
            packed = pack_indices(indices, transparent)
            glyph = (width, height, packed)
            if code in output.mapping:
                index = output.mapping[code]
                old_width, old_height, _old_pixels = output.glyphs[index]
                if (old_width, old_height) != expected_dims:
                    raise AssertionError(f'Cell dimension changed for {name} {character}: {(old_width, old_height)} -> {expected_dims}')
                output.glyphs[index] = glyph
                replaced += 1
            else:
                output.mapping[code] = len(output.glyphs)
                output.glyphs.append(glyph)
                added += 1
            records_by_char[character] = record
        approved_samples = verify_preview_samples(preview, name, records_by_char)
        fallback_symbols = []
        for character in ('»', '—'):
            code = uf_font.utf8key(character)
            if code not in output.mapping and code in current.mapping:
                source_index = current.mapping[code]
                output.mapping[code] = len(output.glyphs)
                output.glyphs.append(current.glyphs[source_index])
                fallback_symbols.append({'character': character, 'codepoint': f'U+{ord(character):04X}'})
        built_bytes = uf_font.write_font(output)
        readback = uf_font.read_font(built_bytes)
        if uf_font.write_font(readback) != built_bytes:
            raise AssertionError(f'Built FFU does not round-trip: {name}')
        if readback.mapping != output.mapping or readback.glyphs != output.glyphs:
            raise AssertionError(f'Built FFU readback differs: {name}')
        output_path = OUTPUT_FONT_DIR / name
        output_path.write_bytes(built_bytes)
        report['fonts'][name] = {'source_sha256': sha256(source_bytes), 'output_sha256': sha256(built_bytes), 'source_glyphs': len(original.glyphs), 'output_glyphs': len(readback.glyphs), 'source_codepoints': len(original.mapping), 'output_codepoints': len(readback.mapping), 'required_han_masks': len(records_by_char), 'han_glyphs_replaced': replaced, 'han_glyphs_added': added, 'preview_mask_hashes_verified': approved_samples, 'fallback_symbols': fallback_symbols, 'output_path': str(output_path)}
        report['fallbacks'].extend(({'font': name, **item} for item in fallback_symbols))
        print(name, f'glyphs={len(readback.glyphs)}', f'replaced={replaced}', f'added={added}', f'approved_masks={approved_samples}', f'fallbacks={len(fallback_symbols)}')
    report_path = LAYOUT / 'font_build_audit.json'
    report_path.write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding='utf-8')
    print(report_path)
if __name__ == '__main__':
    main()
