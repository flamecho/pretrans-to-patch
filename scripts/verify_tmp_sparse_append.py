#!/usr/bin/env python3
"""Verify append-only TMP font tables and a single decoded Alpha8 atlas.

Input trees are adapter-exported native TMP dictionaries. This does not parse
Unity, rasterize fonts, prove source cmap identity or execute target code.
The narrow contract gives each declared codepoint a new glyph and used rect.
"""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

from verify_sparse_raster_patch import AuditError, verify_sparse_raster


def rect(value, width, height):
    keys = ('m_X', 'm_Y', 'm_Width', 'm_Height')
    if not isinstance(value, dict) or any(type(value.get(k)) is not int for k in keys):
        raise AuditError('Expected an integer native glyph rectangle')
    x, y, w, h = (value[k] for k in keys)
    if not (x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= width and y + h <= height):
        raise AuditError('Native glyph rectangle outside atlas')
    return x, y, x + w, y + h


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def unique_rows(rows, key):
    values = [row.get(key) for row in rows]
    if any(type(value) is not int for value in values) or len(set(values)) != len(values):
        raise AuditError('Missing, duplicate or noninteger ' + key)
    return values


def verify_tmp_append(before_font, after_font, before_alpha, after_alpha, additions):
    """additions: [{codepoint, glyph_index, optional tile_sha256}], native table order."""
    if not additions:
        raise AuditError('Declare at least one appended codepoint')
    if before_font.get('m_AtlasPopulationMode') != 0 or before_font.get('m_AtlasTextureIndex') != 0:
        raise AuditError('Only static atlas index zero is supported')
    if before_font.get('m_IsMultiAtlasTexturesEnabled') or len(before_font.get('m_AtlasTextures', [])) != 1:
        raise AuditError('This verifier supports exactly one fixed atlas')
    width, height = before_font.get('m_AtlasWidth'), before_font.get('m_AtlasHeight')
    if type(width) is not int or type(height) is not int or min(width, height) <= 0:
        raise AuditError('Invalid atlas dimensions')
    pad = before_font.get('m_AtlasPadding')
    if type(pad) is not int or pad < 0:
        raise AuditError('Invalid atlas padding')
    old_chars, new_chars = before_font['m_CharacterTable'], after_font['m_CharacterTable']
    old_glyphs, new_glyphs = before_font['m_GlyphTable'], after_font['m_GlyphTable']
    old_used, new_used = before_font['m_UsedGlyphRects'], after_font['m_UsedGlyphRects']
    n = len(additions)
    for old, new in ((old_chars, new_chars), (old_glyphs, new_glyphs), (old_used, new_used)):
        if len(new) != len(old) + n or new[:len(old)] != old:
            raise AuditError('Existing entries changed or append count mismatch')
    unique_rows(new_chars, 'm_Unicode')
    unique_rows(new_glyphs, 'm_Index')
    restored = deepcopy(after_font)
    for key in ('m_CharacterTable', 'm_GlyphTable', 'm_UsedGlyphRects'):
        restored[key] = before_font[key]
    if restored != before_font:
        raise AuditError('Unrelated font metadata changed')
    occupied = [rect(r, width, height) for r in old_used]
    # Used-rect metadata can be incomplete in an adapter export. Protect every
    # old glyph rectangle independently, including its known SDF padding.
    for glyph in old_glyphs:
        r = glyph['m_GlyphRect']
        x, y, w, h = (r[k] for k in ('m_X', 'm_Y', 'm_Width', 'm_Height'))
        if w > 0 and h > 0:
            occupied.append((max(0, x - pad), max(0, y - pad), min(width, x + w + pad), min(height, y + h + pad)))
    boxes, glyph_reports = [], []
    for index, declaration in enumerate(additions):
        cp, gid = declaration.get('codepoint'), declaration.get('glyph_index')
        if type(cp) is not int or not 0 <= cp <= 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
            raise AuditError('Invalid Unicode scalar')
        if type(gid) is not int or gid <= 0:
            raise AuditError('Invalid or .notdef glyph index')
        character = new_chars[len(old_chars) + index]
        glyph = new_glyphs[len(old_glyphs) + index]
        used = new_used[len(old_used) + index]
        if character.get('m_Unicode') != cp or character.get('m_GlyphIndex') != gid or glyph.get('m_Index') != gid:
            raise AuditError('Declared codepoint/glyph does not match appended tables')
        if glyph.get('m_AtlasIndex') != 0:
            raise AuditError('Appended glyph references another atlas')
        outer, inner = rect(used, width, height), rect(glyph['m_GlyphRect'], width, height)
        if not (outer[0] + pad <= inner[0] and outer[1] + pad <= inner[1]
                and inner[2] + pad <= outer[2] and inner[3] + pad <= outer[3]):
            raise AuditError('Glyph rectangle/SDF padding exceeds appended allocation')
        if any(overlaps(outer, prior) for prior in occupied):
            raise AuditError('Appended allocation overlaps an old or new glyph')
        occupied.append(outer)
        left, bottom, right, top = outer
        box = (left, height - top, right, height - bottom)
        boxes.append(box)
        tile = b''.join(after_alpha[y * width + box[0]:y * width + box[2]] for y in range(box[1], box[3]))
        if not tile or max(tile) <= 128:
            raise AuditError('Appended SDF tile has no inside pixels')
        digest = hashlib.sha256(tile).hexdigest()
        if declaration.get('tile_sha256', digest) != digest:
            raise AuditError('Appended tile hash differs from source raster evidence')
        glyph_reports.append({'codepoint': cp, 'glyph_index': gid, 'top_left_box': list(box), 'tile_sha256': digest})
    raster = verify_sparse_raster(before_alpha, after_alpha, width, height, 1, boxes, blank_pixel=b'\0')
    return {'status': 'PASS', 'runtime_tested': False, 'glyphs_added': glyph_reports,
            'all_prior_tables_metrics_and_other_metadata_identical': True, 'raster': raster}


def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('before_font', type=Path)
    p.add_argument('after_font', type=Path)
    p.add_argument('before_alpha', type=Path)
    p.add_argument('after_alpha', type=Path)
    p.add_argument('additions', type=Path)
    args = p.parse_args()
    try:
        read = lambda path: json.loads(path.read_text(encoding='utf-8-sig'))
        result = verify_tmp_append(read(args.before_font), read(args.after_font), args.before_alpha.read_bytes(),
                                   args.after_alpha.read_bytes(), read(args.additions))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, KeyError, TypeError, OSError) as error:
        print('FAIL: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
