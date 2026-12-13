"""Measure translated Beasts fields with the actual two native UF advances."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter
import json
from pathlib import Path
from bws_ffu_font import read_uf, utf8key
from audit_beasts import NAMES
from mouju_targets import plain
from stcm_typed_rewrite import u

def width(text, font):
    for n, value in NAMES.items():
        text = text.replace(f'#Name[{n}]', value)
    return sum((font.glyphs[font.mapping[utf8key(c)]][0] for c in plain(text)))

def inspect(work):
    names = ('advfont.ffu', 'advfont2.ffu')
    fonts = {n: (read_uf((work / 'fonts/SYSTEM/WINDOW/FONT' / n).read_bytes()), read_uf((work / 'fonts_ready' / n).read_bytes())) for n in names}
    bounds = {n: 0 for n in names}
    items = []
    for archive in ('STORY_01', 'STORY_02'):
        for p in (work / 'targets' / archive).rglob('*.json'):
            relative = p.relative_to(work / 'targets' / archive).as_posix().removesuffix('.json')
            source = (work / 'scripts' / archive / relative).read_bytes()
            for field, text in json.loads(p.read_text('utf-8')).items():
                field = int(field)
                old = '' if field < 0 else source[field + 16:field + 16 + u(source, field + 12)].rstrip(b'\x00').decode('utf-8')
                row = {'archive': archive, 'file': relative, 'field': field, 'source': old, 'target': text, 'widths': {}}
                for name, (a, b) in fonts.items():
                    oldwidth, newwidth = (width(old, a), width(text, b))
                    bounds[name] = max(bounds[name], oldwidth)
                    row['widths'][name] = {'source': oldwidth, 'target': newwidth}
                items.append(row)
    bad = [r for r in items if any((v['target'] > bounds[name] for name, v in r['widths'].items()))]
    counts = {name: sum((r['widths'][name]['target'] > bounds[name] for r in bad)) for name in names}
    result = {'bounds': bounds, 'overflow_counts': counts, 'overflows': bad}
    (work / 'width_audit.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Beasts actual glyph width audit', bounds, counts, flush=True)
    for r in sorted(bad, key=lambda r: r['widths']['advfont.ffu']['target'], reverse=True)[:8]:
        print(r, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    inspect(p.parse_args().work)
