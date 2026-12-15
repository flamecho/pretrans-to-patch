"""Actual WenKai advances at the native thirty-point atlas sampling size."""
from pathlib import Path
import json, re, sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from PIL import ImageFont
from fontTools.ttLib import TTFont

def chars():
    c = set('亚麻乃雏')
    for path, key in [(ROOT / 'story_ledger.jsonl', 'target_flat'), (ROOT / 'ui.jsonl', 'source')]:
        if not path.exists():
            continue
        for line in path.read_text('utf8').splitlines():
            c.update(re.sub('<[^>]+>', '', json.loads(line)[key]))
    p = ROOT / 'rich_text/glyphs.txt'
    if p.exists():
        c.update(p.read_text('utf8'))
    c.update(map(chr, range(32, 127)))
    c = {x for x in c if x.isprintable()}
    return c

def make():
    out = {}
    c = chars()
    for weight in ('Light', 'Regular', 'Medium'):
        path = ROOT.parent / 'resources/fonts' / f'LXGWWenKai-{weight}.ttf'
        f = ImageFont.truetype(str(path), 240)
        tt = TTFont(path)
        cm = tt.getBestCmap()
        out[weight] = {x: float(f.getlength(x) / 8) for x in sorted(c) if ord(x) in cm}
        print(weight, 'chars', len(c), 'supported', len(out[weight]), 'missing', ''.join(sorted((x for x in c if ord(x) not in cm))))
    (ROOT / 'font_layout/advances_30.json').write_text(json.dumps(out, ensure_ascii=False), encoding='utf8')
if __name__ == '__main__':
    make()
