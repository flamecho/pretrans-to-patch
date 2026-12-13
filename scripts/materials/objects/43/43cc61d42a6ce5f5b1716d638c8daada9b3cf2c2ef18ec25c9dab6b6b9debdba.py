"""Measure table displays with the actual unmarked native setters/settings."""
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
from collections import defaultdict, Counter
import sys, json, hashlib
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_745e106b6c')]
from ghp_native_renderer import Renderer
from prepare_revision import plain, dump

def main():
    r = Renderer((WORK / 'main.revision.flat').read_bytes(), {k: (WORK / 'fonts' / (k + '.ffu')).read_bytes() for k in ('advfont', 'sysfont')})
    rows = json.loads((WORK / 'reviewed_gbnl_translations.json').read_text('utf-8'))
    maxima = defaultdict(lambda: {'max_right': 0, 'max_height': 0, 'max_rows': 0, 'fields': 0})
    samples = []
    for row in rows:
        file, col = (row['file'], row['column'])
        if file == 'dbLibDate_01.gbin':
            title = col == 16
            size, call, line = (60, 310796, -5) if title else (41, 310976, -5)
        elif file == 'dbLibFreetalk_01.gbin':
            size, call, line = (30, 310796, -5)
        elif file == 'dbLibProfile_02.gbin':
            size, call, line = (41, 310796, -22)
        else:
            size, call, line = (41, 310796, -5)
        q = r.render(row['translation'], font_index=1, font_size=size, spacing=-13, line_spacing=line, padding=0, call_site=call)
        assert ''.join((x['text'] for x in q['lines'])) == plain(row['translation'])
        assert q['flag'] == 8
        m = maxima[file + ':' + str(col)]
        m['fields'] += 1
        right = max((x['right'] for x in q['lines']), default=0)
        height = max((p['y'] for p in q['placements']), default=size / 2) - min((p['y'] for p in q['placements']), default=size / 2) + size
        m['max_right'] = max(m['max_right'], right)
        m['max_height'] = max(m['max_height'], height)
        m['max_rows'] = max(m['max_rows'], len(q['lines']))
        assert right < 960 and height < 720, (row, right, height)
        if len(samples) < 12 or right == m['max_right']:
            samples.append({'file': file, 'row': row['row'], 'text': row['translation'], 'font_size': size, 'lines': q['lines']})
    dump('ui_native_metrics.json', {'fields': len(rows), 'native_metrics': dict(maxima), 'samples': samples, 'main_sha256': hashlib.sha256((WORK / 'main.revision.flat').read_bytes()).hexdigest(), 'font_sha256': {k: hashlib.sha256((WORK / 'fonts' / (k + '.ffu')).read_bytes()).hexdigest() for k in ('advfont', 'sysfont')}, 'verified_constructor_sites': {'date_title': '0x4BC54..0x4BCF8, font 1 / 60 / spacing -13, setter 0x4BE0C', 'date_description': '0x4BCFC..0x4BDAC, font 1 / 41 / spacing -13, setter 0x4BEC0', 'freetalk': '0x4DF3C..0x4DFD8, font 1 / 30 / spacing -13', 'profile_fd': '0x965AC..0x9679C, font 1 / 41 / spacing -13 / line -22', 'training_popup': '0x53700..0x53750, font 1 / 41 / spacing -13'}, 'limits': 'Only full 960x720 logical canvas and native text extents checked here. The actual GPU scene/panel clipping and main-game profile-label binding require runtime confirmation.', 'runtime_tested': False})
    print(json.dumps(dict(maxima), ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
