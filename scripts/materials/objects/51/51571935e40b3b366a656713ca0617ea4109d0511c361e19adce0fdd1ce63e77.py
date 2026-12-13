"""Bake the approved native FFU faces; no glyph resampling or clipped ink."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
from collections import Counter
import sys, json, math, struct, hashlib, unicodedata
import numpy as np
from PIL import ImageFont
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_6d511eef5d')]
from bws_ffu_font import UF, read_uf, write_uf, utf8key
from make_font_comparison import raster, decode, bounds, SAMPLE
import ghp_font_repair as native
native.WORK = WORK

def sha(b):
    return hashlib.sha256(b).hexdigest()

def bake(char, path, w, h, pal, setting):
    face = ImageFont.truetype(str(path), setting['raster_size'] * 4)
    natural = max(w, math.ceil(face.getlength(char) / 4))
    for tries in range(100):
        try:
            p = raster.bake_glyph_round(char, path, natural, h, pal, raster_size=setting['raster_size'], baseline=setting['baseline'], outline=setting['outline_native_pixels'], supersample=4)
        except raster.GlyphClippingError as exc:
            if exc.bounds[1] < 0:
                raise ValueError(('glyph above common baseline canvas', char, exc)) from exc
            if exc.bounds[3] > h:
                h = math.ceil(exc.bounds[3])
                continue
            natural += 2
            continue
        break
    else:
        raise ValueError(('cannot fit', char, w, h))
    if natural > w:
        packed = np.frombuffer(p, dtype=np.uint8).reshape(h, -1)
        idx = np.empty((h, packed.shape[1] * 2), dtype=np.uint8)
        idx[:, ::2] = packed >> 4
        idx[:, 1::2] = packed & 15
        alphas = np.asarray([c[3] for c in pal], dtype=np.uint8)[idx[:, :natural]]
        if alphas[:, w:].max(initial=0) < 32:
            t = next((i for i, c in enumerate(pal) if c[3] == 0))
            crop = np.full((h, (w + 7) // 8 * 8), t, dtype=np.uint8)
            crop[:, :w] = idx[:, :w]
            p = (crop[:, ::2] << 4 | crop[:, 1::2]).tobytes()
            natural = w
    return (natural, h, p)

def main():
    required = set(json.loads((WORK / 'required_characters.json').read_text('utf-8')))
    settings = json.loads((WORK / 'font_comparison_v2.json').read_text('utf-8'))['faces']
    outdir = WORK / 'fonts'
    outdir.mkdir(exist_ok=True)
    report = {}
    for label, weight in [('advfont', 'Heavy'), ('sysfont', 'Bold')]:
        dest = outdir / (label + '.ffu')
        if dest.exists() and (outdir / (label + '.json')).exists():
            report[label] = json.loads((outdir / (label + '.json')).read_text('utf-8'))
            data = dest.read_bytes()
            assert sha(data) == report[label]['sha256']
            cached = read_uf(data)
            if all((utf8key(c) in cached.mapping and c not in report[label]['retained_unused_specials'] for c in required)):
                report[label]['required'] = len(required)
                report[label]['native'] = native.native_font_proof(data, required)
                (outdir / (label + '.json')).write_text(json.dumps(report[label], ensure_ascii=False, indent=2), encoding='utf-8')
                print('verified cached', label, flush=True)
                continue
        setting = next((s for s in settings if s['native_font'] == label and f'{weight}（' in s['label']))
        path = Path(setting['font_path'])
        assert sha(path.read_bytes()) == setting['font_sha256']
        with TTFont(path) as ft:
            cmap = ft.getBestCmap()
        source = (WORK / 'source_fonts' / (label + '.ffu')).read_bytes()
        old = read_uf(source)
        assert write_uf(old) == source
        missing = sorted((c for c in required if ord(c) not in cmap))
        assert not missing, ('required missing cmap', label, missing)
        pal = [tuple((old.prefix[8 + 4 * i + j] for j in (2, 1, 0, 3))) for i in range(16)]
        new = UF(old.header, old.prefix, old.footer, list(old.glyphs), dict(old.mapping))
        counts = Counter()
        retained = []
        grew = []
        codes = {}
        done = set()
        for key, index in old.mapping.items():
            try:
                c = key.to_bytes((key.bit_length() + 7) // 8 or 1, 'big').decode('utf-8')
            except UnicodeError:
                continue
            if len(c) == 1:
                codes[c] = index
        for c in required:
            if c not in codes:
                codes[c] = len(new.glyphs)
                new.mapping[utf8key(c)] = len(new.glyphs)
                new.glyphs.append((82, 99, b'') if label == 'advfont' else (30, 33, b''))
                counts['added'] += 1
        for ci, (char, index) in enumerate(codes.items()):
            if index in done:
                continue
            done.add(index)
            w, h, prev = new.glyphs[index]
            category = unicodedata.category(char)
            if ord(char) not in cmap or category in ('Cc', 'Cf') or category.startswith('M'):
                assert char not in required, (char, category)
                retained.append(char)
                continue
            try:
                cell = bake(char, path, w, h, pal, setting)
            except ValueError:
                if char in required:
                    raise
                retained.append(char)
                continue
            if not char.isspace():
                assert decode(*cell, old.prefix).getchannel('A').getextrema()[1] >= 32, char
            new.glyphs[index] = cell
            counts['replaced'] += 1
            if cell[:2] != (w, h):
                grew.append({'char': char, 'old': [w, h], 'new': list(cell[:2])})
            if ci % 500 == 0:
                print(label, ci, '/', len(codes), 'glyphs', flush=True)
        data = write_uf(new)
        check = read_uf(data)
        assert check.mapping == new.mapping and check.glyphs == new.glyphs and (write_uf(check) == data)
        assert check.prefix == old.prefix and check.footer == old.footer
        for rec in setting['sample_records']:
            c = rec['character']
            w, h, p = check.glyphs[check.mapping[utf8key(c)]]
            assert sha(struct.pack('>BBHI', w, h, len(p), 0) + p) == rec['sha256'], (label, c, 'approved preview mismatch')
        proof = native.native_font_proof(data, required)
        info = {'font': setting, 'counts': dict(counts), 'original': len(old.glyphs), 'glyphs': len(check.glyphs), 'required': len(required), 'native': proof, 'width_growth': grew, 'retained_unused_specials': retained, 'source_sha256': sha(source), 'sha256': sha(data), 'runtime_tested': False}
        dest.write_bytes(data)
        (outdir / (label + '.json')).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf-8')
        report[label] = info
        print('FONT PASS', label, len(data), counts, flush=True)
    (WORK / 'font_build_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    main()
