"""Build WenKai UTF-8 UF fonts for both native Flower & Snow text windows."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from fontTools.ttLib import TTFont
from PIL import ImageFont
from bws_ffu_font import read_uf, write_uf, UF, glyph, utf8key

def build(work, font_path):
    targets = json.loads((work / 'targets/proof.json').read_text('utf-8'))
    required = set(targets['required_characters'])
    with TTFont(font_path) as face:
        cmap = face.getBestCmap()
    assert all((ord(c) in cmap for c in required)), 'Missing WenKai characters: ' + ''.join((c for c in required if ord(c) not in cmap))
    out = work / 'fonts_ready'
    out.mkdir(exist_ok=True)
    reports = {}
    for name, height, size, baseline in [('advfont1.ffu', 66, 58, 52), ('msgfont.ffu', 106, 84, 86)]:
        source = (work / 'fonts' / name).read_bytes()
        old = read_uf(source)
        assert write_uf(old) == source and len(old.glyphs) == 7110 and all((g[1] == height for g in old.glyphs))
        assert utf8key('ア') in old.mapping and 33601 not in old.mapping
        new = UF(old.header, old.prefix, old.footer, list(old.glyphs), dict(old.mapping))
        face = ImageFont.truetype(str(font_path), size)
        count = Counter()
        added = []
        for c in sorted(required):
            code = utf8key(c)
            if c.isspace() and code in new.mapping:
                continue
            data = glyph(face, c, height, baseline, palette=new.prefix)
            if code in new.mapping:
                new.glyphs[new.mapping[code]] = data
                count['replaced'] += 1
            else:
                index = len(new.glyphs)
                new.mapping[code] = index
                new.glyphs.append(data)
                added.append({'char': c, 'code': hex(code), 'index': index})
                count['added'] += 1
        payload = write_uf(new)
        check = read_uf(payload)
        assert write_uf(check) == payload and check.mapping == new.mapping and (check.glyphs == new.glyphs)
        for c in required:
            assert utf8key(c) in check.mapping
            if not c.isspace():
                assert check.glyphs[check.mapping[utf8key(c)]] == glyph(face, c, height, baseline, palette=check.prefix)
        dest = out / name
        dest.write_bytes(payload)
        reports[name] = {'source_sha256': hashlib.sha256(source).hexdigest(), 'sha256': hashlib.sha256(payload).hexdigest(), 'required': len(required), 'original_glyphs': len(old.glyphs), 'output_glyphs': len(new.glyphs), 'counts': dict(count), 'height': height, 'font_size': size, 'baseline': baseline, 'extension': added}
        print('Native WenKai UF readback PASS', name, dict(count), len(payload), flush=True)
    report = {'font_source_sha256': hashlib.sha256(font_path.read_bytes()).hexdigest(), 'fonts': reports, 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--font', type=Path, default=Path(__file__).resolve().parents[1] / 'resources/fonts/LXGWWenKai-Regular.ttf')
    a = p.parse_args()
    build(a.work, a.font)
