"""Scan all CDAR entries of the PSP 'Haruka 3 Unmei no Labyrinth' DATA.BIN
and report text-likeness, so we can locate the script + tables."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
import sys
import zlib
sys.path.insert(0, _ptp_config.value('input_d871e38f45'))
from cdar import CDAR
PATH = _ptp_config.value('input_d77f38f70a')

def text_score(b):
    """Fraction of bytes that look like SJIS text (2-byte kanji / 1-byte kana)."""
    if not b:
        return 0.0
    good = 0
    i = 0
    n = len(b)
    while i < n:
        c = b[i]
        if 129 <= c <= 159 or 224 <= c <= 239:
            if i + 1 < n:
                good += 2
                i += 2
            else:
                i += 1
        elif 161 <= c <= 223:
            good += 1
            i += 1
        else:
            i += 1
    return good / n

def kanji_count(b):
    cnt = 0
    i = 0
    n = len(b)
    while i < n:
        c = b[i]
        if c in (32,):
            if i + 2 < n:
                L = b[i + 1]
                if 1 <= L <= 600 and i + 2 + L <= n:
                    cnt += 1
            i += 1
        elif 129 <= c <= 159 or 224 <= c <= 239:
            i += 2
        else:
            i += 1
    return cnt

def main():
    arc = CDAR(PATH)
    print('entries =', arc.count)
    rows = []
    for i in range(arc.count):
        o, d, s = arc.entries[i]
        try:
            blob = arc.data(i)
        except Exception as e:
            rows.append((i, o, d, s, -1, 0, 'ERR:%s' % e))
            continue
        ts = text_score(blob)
        rows.append((i, o, d, s, len(blob), ts, ''))
    rows.sort(key=lambda r: -(r[5] * r[4]))
    print('%-6s %-12s %-12s %-6s %-6s %s' % ('idx', 'offset', 'decompSize', 'size', 'score', 'head'))
    for r in rows[:40]:
        i, o, d, s, ln, ts, err = r
        try:
            head = arc.data(i)[:24]
        except Exception:
            head = b''
        print('%-6d %-12d %-12d %-6d %-6.3f %s' % (i, o, d, s, ts, head.hex()))
    print('--- big entries ---')
    rows.sort(key=lambda r: -r[4])
    for r in rows[:30]:
        i, o, d, s, ln, ts, err = r
        print('%-6d len=%-10d score=%.3f' % (i, ln, ts))
if __name__ == '__main__':
    main()
