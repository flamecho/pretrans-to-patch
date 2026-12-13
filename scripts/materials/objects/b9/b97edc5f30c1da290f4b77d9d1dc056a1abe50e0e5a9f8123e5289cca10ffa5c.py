"""Bake approved faces with joint CP932 aliases and native UF pixel readback."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'adapters'))
from bws_ffu_font import read_uf, write_uf
from make_font_preview import raster, FONTS, SAMPLE
from inspect_fonts_and_donor import decode_native
from fontTools.ttLib import TTFont

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def visible(text):
    return re.sub('#[A-Za-z]+\\[[^\\]]*\\]|#n', '', text)

def main():
    out = HERE / 'font_ready'
    if out.exists():
        assert (out / 'proof.json').exists()
        assert json.loads((out / 'proof.json').read_text('utf-8'))['status'] == 'PREFLIGHT_CLIPPING_REVIEW'
    out.mkdir(exist_ok=True)
    required = set(SAMPLE)
    for line in (HERE / 'reports/wording_frozen.jsonl').open(encoding='utf-8'):
        required.update(visible(json.loads(line)['translation']))
    tables = json.loads((HERE / 'reports/table_translations_authored.json').read_text('utf-8'))
    retained = set((chr(c) for c in range(32, 127)))
    for row in tables:
        required.update(visible(row['translation']))
        if row['translation_source'] == 'preserved.input_repertoire':
            retained.update(row['source'])
    for row in json.loads((HERE / 'reports/native_translations_frozen.json').read_text('utf-8')):
        required.update(visible(row['translation']))
    required = {c for c in required if ord(c) >= 32}
    retained = {c for c in retained if ord(c) >= 32}
    originals = {}
    fonts = {}
    for name in ('msgfont.ffu', 'sysfont.ffu', 'utf_msgfont.ffu'):
        originals[name] = (HERE / 'original_members/SYSTEM/window/font' / name).read_bytes()
        fonts[name] = read_uf(originals[name])
        assert write_uf(fonts[name]) == originals[name]
    cpfonts = [fonts[k] for k in ('msgfont.ffu', 'sysfont.ffu')]
    encoding, reserved = ({}, [set(), set()])
    for c in sorted(required | retained):
        try:
            code = c.encode('cp932')
        except UnicodeError:
            continue
        number = int.from_bytes(code, 'big')
        if all((number in f.mapping for f in cpfonts)) and code.decode('cp932') == c:
            encoding[c] = code.hex()
            for f, indices in zip(cpfonts, reserved):
                indices.add(f.mapping[number])
    for c in retained:
        code = int.from_bytes(c.encode('cp932'), 'big')
        for f, indices in zip(cpfonts, reserved):
            if code in f.mapping:
                indices.add(f.mapping[code])
    if '—' in required:
        assert '―' not in required | retained
        encoding['—'] = '815c'
        for f, indices in zip(cpfonts, reserved):
            indices.add(f.mapping[33116])
    candidates = []
    for number in sorted(set(cpfonts[0].mapping) & set(cpfonts[1].mapping), reverse=True):
        if number < 33088 or number > 64764:
            continue
        code = number.to_bytes(2, 'big')
        try:
            previous = code.decode('cp932')
        except UnicodeError:
            continue
        if len(previous) != 1 or any((f.mapping[number] in indices for f, indices in zip(cpfonts, reserved))):
            continue
        if any((f.glyphs[f.mapping[number]][:2] != shape for f, shape in zip(cpfonts, ((64, 76), (31, 45))))):
            continue
        candidates.append((number, previous))
        for f, indices in zip(cpfonts, reserved):
            indices.add(f.mapping[number])
    extra = sorted(required - encoding.keys())
    assert len(extra) <= len(candidates), (len(extra), len(candidates))
    extension = []
    for c, (number, previous) in zip(extra, candidates):
        encoding[c] = number.to_bytes(2, 'big').hex()
        extension.append({'char': c, 'code': encoding[c], 'previous': previous})
    assert required <= encoding.keys()
    preview = json.loads((HERE / 'previews/font_approval_v1/font_approval_manifest.json').read_text('utf-8'))
    approved_rows = preview if isinstance(preview, list) else preview.get('fonts', preview.get('faces'))
    assert isinstance(approved_rows, list), preview.keys()
    results, clipping, retained_native, bearing_repairs = ([], [], [], [])
    for name, family, settings in (('msgfont.ffu', 'ChillRoundFRegular.otf', dict(raster_size=66, baseline=57, outline=1.5, embolden=0)), ('sysfont.ffu', 'SourceHanSerifSC-SemiBold.otf', dict(raster_size=30, baseline=27, outline=0, embolden=0.5)), ('utf_msgfont.ffu', 'ChillRoundFRegular.otf', dict(raster_size=66, baseline=57, outline=0, embolden=0))):
        native = fonts[name]
        face = FONTS / family
        with TTFont(face) as tt:
            cmap = tt.getBestCmap()
        palette = [(255, 255, 255, i * 17) for i in range(16)]
        if native.prefix:
            palette = [(native.prefix[8 + i * 4 + 2], native.prefix[8 + i * 4 + 1], native.prefix[8 + i * 4], native.prefix[8 + i * 4 + 3]) for i in range(16)]
        original_dimensions = [r[:2] for r in native.glyphs]
        baked = {}
        for c in sorted(required):
            code = int.from_bytes(c.encode('utf-8'), 'big') if name.startswith('utf_') else int(encoding[c], 16)
            if code not in native.mapping:
                assert name.startswith('utf_')
                native.mapping[code] = len(native.glyphs)
                native.glyphs.append((64, 76, b'\x00' * (32 * 76)))
            index = native.mapping[code]
            w, h, old = native.glyphs[index]
            if ord(c) not in cmap:
                assert c in retained and c not in SAMPLE, (name, c)
                retained_native.append({'font': name, 'char': c, 'reason': 'Native input glyph; absent in candidate cmap'})
                continue
            if c.isspace():
                continue
            try:
                pixels = raster.bake_glyph_round(c, face, w, h, palette, supersample=4, **settings)
            except raster.GlyphClippingError as error:
                x0, y0, x1, y1 = error.bounds
                if name == 'msgfont.ffu' and c in '笔肤':
                    corrected = dict(settings, outline=1.25)
                    shift = 0.25 if c == '笔' else -1.0
                    pixels = raster.bake_glyph_round(c, face, w, h, palette, supersample=4, x_offset=shift, **corrected)
                    bearing_repairs.append({'font': name, 'char': c, 'x_offset': shift, 'outline': 1.25, 'original_bounds': error.bounds, 'raster_size_preserved': True})
                elif 0 <= y0 and y1 <= h and (x1 - x0 <= w):
                    shift = max(-x0, min(0, w - x1))
                    pixels = raster.bake_glyph_round(c, face, w, h, palette, supersample=4, x_offset=shift, **settings)
                    bearing_repairs.append({'font': name, 'char': c, 'x_offset': shift, 'original_bounds': error.bounds})
                elif c in '—①②③─●Ｗ':
                    symbol = '―' if c == '—' else c
                    original_font = read_uf(originals[name])
                    scheme = 'utf-8' if name.startswith('utf_') else 'cp932'
                    original_code = int.from_bytes(symbol.encode(scheme), 'big')
                    native_symbol = original_font.glyphs[original_font.mapping[original_code]]
                    assert native_symbol[:2] == (w, h)
                    pixels = native_symbol[2]
                    retained_native.append({'font': name, 'char': c, 'native_symbol': symbol, 'reason': 'Continuous stroke/circle/fullwidth Latin exceeds immutable native cell; retain original exact-size symbol without clipping or scaling'})
                else:
                    clipping.append({'font': name, 'char': c, 'cell': [w, h], 'bounds': error.bounds})
                    continue
            if index in baked:
                assert baked[index] == (c, pixels), (name, c, baked[index][0])
            baked[index] = (c, pixels)
            native.glyphs[index] = (w, h, pixels)
        data = write_uf(native)
        check = read_uf(data)
        assert check.glyphs == native.glyphs and check.mapping == native.mapping
        assert all((r[:2] == shape for r, shape in zip(check.glyphs, original_dimensions)))
        assert check.prefix == read_uf(originals[name]).prefix
        approved = next((r for r in approved_rows if r['member'] == name))
        sample = read_uf(Path(approved['sample_ffu']).read_bytes())
        for c in SAMPLE:
            code = int.from_bytes(c.encode(approved['scheme']), 'big')
            assert check.glyphs[check.mapping[code]] == sample.glyphs[sample.mapping[code]], (name, c)
        (out / name).write_bytes(data)
        results.append({'font': name, 'family': family, 'settings': settings, 'sha256': sha(data), 'original_sha256': sha(originals[name]), 'baked': len(baked), 'glyphs': len(native.glyphs), 'dimensions_preserved': True, 'approved_ten_pixels_identical': True})
        print(name, len(baked), 'baked', len(clipping), 'clipping leads', flush=True)
    proof = {'encoding': encoding, 'extension': extension, 'required': ''.join(sorted(required)), 'retained_input_repertoire': ''.join(sorted(retained)), 'fonts': results, 'clipping': clipping, 'retained_native': retained_native, 'bearing_repairs': bearing_repairs, 'runtime_tested': False, 'status': 'PREFLIGHT_CLIPPING_REVIEW' if clipping else 'BAKED_STATIC_PASS'}
    (out / 'proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    assert not clipping, (len(clipping), 'See font_ready/proof.json')
if __name__ == '__main__':
    main()
