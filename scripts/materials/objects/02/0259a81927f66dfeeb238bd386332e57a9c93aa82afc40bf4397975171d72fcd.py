"""Measure original/translated slots using each native bitmap font's advances."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from bws_ffu_font import read_uf, utf8key
from mouju_targets import MARK
from stcm_typed_rewrite import u

def width(text, font):
    text = text.replace('#Name[1]', 'ティアナ').replace('#Name[2]', 'ティアナ')
    text = MARK.sub('', text)
    total = 0
    for c in text:
        code = utf8key(c)
        assert code in font.mapping, (c, hex(code), text)
        total += font.glyphs[font.mapping[code]][0]
    return total

def inspect(work):
    fonts = {name: (read_uf((work / 'fonts' / name).read_bytes()), read_uf((work / 'fonts_ready' / name).read_bytes())) for name in ('advfont1.ffu', 'msgfont.ffu')}
    bounds = defaultdict(int)
    items = []
    stats = Counter()
    for archive in ('GAME_01', 'GAME_02'):
        for p in (work / 'targets' / archive).rglob('*.json'):
            relative = p.relative_to(work / 'targets' / archive).as_posix().removesuffix('.json')
            data = (work / 'scripts' / archive / relative).read_bytes()
            for f, text in json.loads(p.read_text('utf-8')).items():
                field = int(f)
                if field < 0:
                    old = ''
                else:
                    length = u(data, field + 12)
                    old = data[field + 16:field + 16 + length].rstrip(b'\x00').decode('utf-8')
                entry = {'archive': archive, 'file': relative, 'field': field, 'source': old, 'target': text, 'widths': {}}
                for name, (a, b) in fonts.items():
                    before = width(old, a)
                    after = width(text, b)
                    bounds[name] = max(bounds[name], before)
                    entry['widths'][name] = {'source': before, 'target': after}
                items.append(entry)
    bad = [e for e in items if any((v['target'] > bounds[name] for name, v in e['widths'].items()))]
    for e in bad:
        for name, v in e['widths'].items():
            stats[name] += v['target'] > bounds[name]
    report = {'bounds': dict(bounds), 'overflow_counts': dict(stats), 'overflows': bad}
    (work / 'width_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Width audit', dict(bounds), dict(stats), flush=True)
    for e in sorted(bad, key=lambda e: e['widths']['msgfont.ffu']['target'], reverse=True)[:12]:
        print(e, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    inspect(p.parse_args().work)
