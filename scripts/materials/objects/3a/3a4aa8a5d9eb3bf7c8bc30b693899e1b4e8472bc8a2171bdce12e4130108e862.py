"""Render both native 48-pixel UF story fonts as WenKai with UTF-8 indices."""
import argparse
import hashlib
import json
from pathlib import Path
from fontTools.ttLib import TTFont
from PIL import ImageFont
from bws_ffu_font import UF, read_uf, write_uf, glyph, utf8key

def build(work, font_path):
    target = json.loads((work / 'targets/proof.json').read_text('utf-8'))
    required = set(target['required_characters'])
    with TTFont(font_path) as ft:
        cmap = ft.getBestCmap()
    assert all((ord(c) in cmap for c in required)), ''.join((c for c in required if ord(c) not in cmap))
    out = work / 'fonts_ready'
    out.mkdir(exist_ok=True)
    reports = {}
    size = 46
    baseline = 40
    height = 48
    for name, count in [('advfont.ffu', 7318), ('advfont2.ffu', 7317)]:
        source = (work / 'fonts/SYSTEM/WINDOW/FONT' / name).read_bytes()
        old = read_uf(source)
        assert write_uf(old) == source and len(old.glyphs) == count and all((g[1] == height for g in old.glyphs))
        assert utf8key('ア') in old.mapping and 33601 not in old.mapping
        new = UF(old.header, old.prefix, old.footer, list(old.glyphs), dict(old.mapping))
        face = ImageFont.truetype(str(font_path), size)
        extension = []
        for c in sorted(required):
            code = utf8key(c)
            if c.isspace() and code in new.mapping:
                continue
            data = glyph(face, c, height, baseline, palette=new.prefix)
            if code in new.mapping:
                new.glyphs[new.mapping[code]] = data
            else:
                index = len(new.glyphs)
                new.mapping[code] = index
                new.glyphs.append(data)
                extension.append({'char': c, 'code': hex(code), 'index': index})
        payload = write_uf(new)
        actual = read_uf(payload)
        assert actual.mapping == new.mapping and actual.glyphs == new.glyphs and (write_uf(actual) == payload)
        for c in required:
            assert utf8key(c) in actual.mapping
            if not c.isspace():
                assert actual.glyphs[actual.mapping[utf8key(c)]] == glyph(face, c, height, baseline, palette=actual.prefix)
        (out / name).write_bytes(payload)
        reports[name] = {'original_glyphs': count, 'output_glyphs': len(new.glyphs), 'required': len(required), 'added': len(extension), 'source_sha256': hashlib.sha256(source).hexdigest(), 'sha256': hashlib.sha256(payload).hexdigest(), 'height': height, 'font_size': size, 'baseline': baseline, 'extension': extension}
        print('Beasts native UF readback PASS', name, len(required), len(extension), len(payload), flush=True)
    (out / 'proof.json').write_text(json.dumps({'fonts': reports, 'font_source_sha256': hashlib.sha256(font_path.read_bytes()).hexdigest(), 'runtime_tested': False}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--font', type=Path, default=Path(__file__).resolve().parents[1] / 'resources/fonts/LXGWWenKai-Regular.ttf')
    a = p.parse_args()
    build(a.work, a.font)
