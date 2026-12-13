"""Measure the exact native consumer with final fonts and retained marker input."""
import struct
from project import *
from verify_beasts_wrap import BeastsRenderer
from build_beasts_wrap import BODY, LOG, NOVEL

def main():
    files = [WORK / 'fonts_full' / name for name in ('sysfont.ffu', 'advfont.ffu', 'advfont2.ffu')]
    if not all((p.is_file() for p in files)):
        print('Final fonts not all present yet')
        return
    image = (WORK / 'native_v101/main.patched.flat').read_bytes()
    current = BeastsRenderer(image, [p.read_bytes() for p in files])
    evidence = []
    for index in (1, 2):
        for size in (28, 32):
            for site in (BODY, LOG, NOVEL):
                for text in ('~BP~中文。ABCj，专化心', '~BP~中文，#n世界。', '~BP~' + '中' * 80):
                    result = current.render(text, font_index=index, font_size=size, spacing=-3, padding=156 if site == BODY else 0, call_site=site, line_spacing=-4)
                    evidence.append({'font_index': index, 'size': size, 'site': hex(site), 'result': result})
                    print(index, size, hex(site), repr(text[:20]), 'lines', result['lines'], 'flag', hex(result['flag']))
                    if len(text) < 40:
                        print('placements', [(r['char'], round(r['left'], 3), round(r['right'], 3), round(r['y'], 3)) for r in result['placements']])
    save(WORK / 'layout/native_metric_probe.json', evidence)
if __name__ == '__main__':
    main()
