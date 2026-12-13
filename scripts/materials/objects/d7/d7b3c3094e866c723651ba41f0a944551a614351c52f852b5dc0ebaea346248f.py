"""Fast full scan: decompress every CDAR entry, score Shift-JIS text density."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
import sys
sys.path.insert(0, _ptp_config.value('input_daad5b2500'))
from cdar2 import CDAR
PATH = _ptp_config.value('input_3632747473')
LEAD = re.compile(b'[\\x88-\\x9f\\xe0-\\xef]')
KANA = re.compile(b'\\x82[\\xa0-\\xf1]')
TEXT = re.compile(b'(?:[\\x82-\\x9f\\xe0-\\xef][\\x40-\\xfc]){6,}')
arc = CDAR(PATH)
rows = []
for i in range(arc.count):
    try:
        blob = arc.data(i)
    except Exception as e:
        rows.append((i, 0, 0, 0, 0, str(e)))
        continue
    n = len(blob) or 1
    leads = len(LEAD.findall(blob))
    kana = len(KANA.findall(blob))
    runs = len(TEXT.findall(blob))
    rows.append((i, len(blob), leads / n, kana, runs, ''))
rows.sort(key=lambda r: -(r[3] + r[4] * 5))
print('%-6s %-10s %-8s %-8s %-8s' % ('idx', 'len', 'lead%', 'kana', 'runs'))
for r in rows[:50]:
    i, ln, sc, kana, runs, err = r
    print('%-6d %-10d %-8.3f %-8d %-8d %s' % (i, ln, sc, kana, runs, err))
print('=== entries with runs>=50, sorted by len ===')
rs = [r for r in rows if r[4] >= 50]
rs.sort(key=lambda r: -r[4])
for r in rs[:40]:
    i, ln, sc, kana, runs, err = r
    print('idx=%-6d len=%-9d runs=%-6d kana=%-7d lead%%=%.3f' % (i, ln, runs, kana, sc))
