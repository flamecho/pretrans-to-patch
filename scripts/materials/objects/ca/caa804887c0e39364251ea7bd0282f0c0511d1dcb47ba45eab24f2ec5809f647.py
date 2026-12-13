"""Read actual mapped BC3 tiles with an independent decoder, never a font fallback."""
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_3ea5b09f24'))
from revision_common import *
import full_font_bake as bake
import native_font_preview as preview
import struct, mmap, unicodedata
import texture2ddecoder
from PIL import Image, ImageFont

def tile_bytes(atlas, rect):
    x, y, right, bottom = rect
    width = right - x
    height = bottom - y
    return b''.join((atlas[128 + ((y // 4 + j) * 2048 + x // 4) * 16:128 + ((y // 4 + j) * 2048 + x // 4) * 16 + width * 4] for j in range(height // 4)))

def recover_incremental_notes():
    """Recover notes omitted by an older incremental manifest writer."""
    import copy
    manifest = json.loads((REPORT / 'font-preview-manifest-r2-bold700.json').read_text('utf8'))
    profiles = []
    needed = bake.required()
    for p in manifest['profiles']:
        path = bake.OUT / (p['map'] + '.audit.json')
        audit = json.loads(path.read_text('utf8'))
        if p['id'] in ('name', 'name_white'):
            original = bake.native_rows(WORK / ('original_' + p['map']))
            final = preview.read_rows(bake.OUT / p['map'])
            repairs = []
            for row in original:
                rect = preview.rectangle(row)
                if not (0 <= rect[0] < rect[2] <= 8192 and 0 <= rect[1] < rect[3] <= 8192) or any((v % 4 for v in rect)):
                    k = struct.unpack_from('<I', row)[0]
                    repairs.append({'character': bake.decode_key(k), 'original_record_hex': bytes(row).hex(), 'repaired_record_hex': final[k].hex(), 'reason': '原版UV未对齐或越界；移到BC3整格，其中乃的无效width=65535修正为44。'})
            audit['native_mapping_repairs'] = repairs
        if p['id'] == 'name_white':
            font = ImageFont.truetype(p['font_metadata']['path'], round(p['raster']['em'] * preview.SCALE))
            exceptions = []
            for g in audit['glyphs']:
                c = g['character']
                if not (c.isalpha() and unicodedata.east_asian_width(c) not in ('W', 'F')):
                    continue
                x, y, r, b = g['rectangle']
                try:
                    bake.raster(c, p, font, r - x, b - y)
                except AssertionError:
                    assert c not in needed and c not in p['samples']
                    for radius in (3.75, 3.5, 3.25, 3, 2.75, 2.5, 2.25, 2, 1.75, 1.5, 1.25, 1, 0.75, 0.5, 0.25, 0):
                        pp = copy.deepcopy(p)
                        pp['embolden_radius'] = radius
                        try:
                            tile = bake.raster(c, pp, font, r - x, b - y)
                        except AssertionError:
                            continue
                        if sha(bake.bc3(tile)) == g['bc3_sha256']:
                            exceptions.append({'character': c, 'radius': radius, 'original_radius': 4, 'reason': '未用于本次译文的原生输入扩展字符，扩张按字格余量限制；保留字体、字号、共同基线和advance。'})
                            break
                    else:
                        raise ValueError(('CANNOT_RECOVER_NATIVE_EXPANSION', c))
            audit['nonrequired_input_expansion_exceptions'] = exceptions
        audit['narrow_alphabet_advance_alignment'] = 'natural advance, common baseline, profile optical offset'
        save(path, audit)
        profiles.append(audit)
    save(REPORT / 'full-font-bake-manifest.json', {'profiles': profiles, 'approved_preview_manifest_sha256': sha((REPORT / 'font-preview-manifest-r2-bold700.json').read_bytes()), 'runtime_tested': False})

def refresh_narrow():
    manifest = json.loads((REPORT / 'font-preview-manifest-r2-bold700.json').read_text('utf8'))
    counts = {}
    for p in manifest['profiles']:
        audit_path = bake.OUT / (p['map'] + '.audit.json')
        a = json.loads(audit_path.read_text('utf8'))
        assert sha((bake.OUT / p['atlas']).read_bytes()) == a['atlas_sha256']
        font = ImageFont.truetype(p['font_metadata']['path'], round(p['raster']['em'] * preview.SCALE))
        changes = []
        radii = {e['character']: e['radius'] for e in a.get('nonrequired_input_expansion_exceptions', [])}
        with (bake.OUT / p['atlas']).open('r+b') as stream:
            mm = mmap.mmap(stream.fileno(), 0)
            for g in a['glyphs']:
                c = g['character']
                if not (c.isalpha() and unicodedata.east_asian_width(c) not in ('W', 'F')):
                    continue
                import copy
                pp = copy.deepcopy(p)
                if c in radii:
                    pp['embolden_radius'] = radii[c]
                x, y, right, bottom = g['rectangle']
                w = right - x
                h = bottom - y
                expected = bake.bc3(bake.raster(c, pp, font, w, h))
                old = tile_bytes(mm, g['rectangle'])
                assert sha(old) == g['bc3_sha256']
                if old != expected:
                    assert c not in p['samples']
                    stride = w * 4
                    for j in range(h // 4):
                        off = 128 + ((y // 4 + j) * 2048 + x // 4) * 16
                        mm[off:off + stride] = expected[j * stride:(j + 1) * stride]
                    changes.append({'character': c, 'before': sha(old), 'after': sha(expected)})
                    g['bc3_sha256'] = sha(expected)
            mm.flush()
            mm.close()
        a['atlas_sha256'] = sha((bake.OUT / p['atlas']).read_bytes())
        a['narrow_alphabet_advance_alignment'] = 'natural advance, common baseline, profile optical offset'
        a['narrow_alignment_refresh'] = changes
        save(audit_path, a)
        counts[p['id']] = len(changes)
    save(REPORT / 'narrow-alphabet-alignment-refresh.json', counts)
    bake.main()

def verify(directory=bake.OUT, report_name='complete-font-independent-verification.json'):
    manifest = json.loads((REPORT / 'font-preview-manifest-r2-bold700.json').read_text('utf8'))
    needed = bake.required()
    results = []
    for p in manifest['profiles']:
        raw = (directory / p['map']).read_bytes()
        n = struct.unpack_from('<I', raw)[0]
        assert len(raw) == 4 + 28 * n
        rows = [raw[4 + 28 * i:4 + 28 * (i + 1)] for i in range(n)]
        keys = [struct.unpack_from('<I', r)[0] for r in rows]
        assert keys == sorted(keys)
        bykey = {struct.unpack_from('<I', r)[0]: r for r in rows}
        by_key_rect = {(struct.unpack_from('<I', r)[0], preview.rectangle(r)): r for r in rows}
        assert {preview.key(c) for c in needed} <= bykey.keys()
        audit = json.loads((bake.OUT / (p['map'] + '.audit.json')).read_text('utf8'))
        assert sha(raw) == audit['map_sha256']
        data = (directory / p['atlas']).read_bytes()
        assert len(data) == 67108992 and data[:4] == b'DDS ' and (data[84:88] == b'DXT5')
        assert sha(data) == audit['atlas_sha256']
        tiles = {}
        samples = []
        for g in audit['glyphs']:
            rect = tuple(g['rectangle'])
            c = g['character']
            row = by_key_rect[preview.key(c), rect]
            assert preview.rectangle(row) == rect
            assert all((0 <= v <= 8192 and v % 4 == 0 for v in rect))
            encoded = tile_bytes(data, rect)
            assert sha(encoded) == g['bc3_sha256']
            if rect in tiles:
                continue
            x, y, r, b = rect
            rgba = texture2ddecoder.decode_bc3(encoded, r - x, b - y)
            alpha = rgba[3::4]
            if not c.isspace():
                assert max(alpha) > 0, ('EMPTY_GLYPH', p['id'], c)
            tiles[rect] = True
            if c in p['samples']:
                assert row.hex() == p['samples'][c]['native_map_record_hex']
                assert sha(encoded) == p['samples'][c]['candidate_bc3_sha256']
                samples.append(c)
        assert set(samples) == set(p['samples'])
        results.append({'id': p['id'], 'map_rows': n, 'unique_keys': len(bykey), 'independently_decoded_tiles': len(tiles), 'required_characters': len(needed), 'missing_required': [], 'approved_sample_matches': samples, 'atlas_sha256': sha(data), 'map_sha256': sha(raw), 'decoder': 'texture2ddecoder.decode_bc3'})
        print('Verified', p['id'], len(tiles), 'tiles', flush=True)
    save(REPORT / report_name, {'profiles': results, 'runtime_tested': False})
    return results
if __name__ == '__main__':
    if '--refresh-narrow' in sys.argv:
        refresh_narrow()
    if '--recover-notes' in sys.argv:
        recover_incremental_notes()
    verify()
    progress('四套完整字库已独立解码逐字检查，实际字表所需字符齐全，批准十字的原生字格和压缩字块均逐一相同。')
