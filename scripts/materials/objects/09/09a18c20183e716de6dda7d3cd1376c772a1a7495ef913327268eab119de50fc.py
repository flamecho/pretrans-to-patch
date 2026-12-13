raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
import corda_text as ct
OP2 = {93, 91, 35, 70, 69}
OP3 = {126}
OP1 = (set(range(0, 64)) | {64, 92, 127}) - OP2 - OP3

def is_text(b):
    return 64 <= b <= 126 or 128 <= b <= 252

def walk(data):
    """Yield events: ('TXT', bytes, off) ('TERM', val, off) ('OP', op, off)."""
    ev = []
    i = 0
    n = len(data)
    while i < n:
        b = data[i]
        if b in (32, 37):
            ln = data[i + 1]
            seg = data[i + 2:i + 2 + ln]
            if len(seg) == ln and ln > 0 and all((is_text(x) for x in seg)):
                ev.append(('TXT', seg, i, b))
                i += 2 + ln
                continue
        if b == 93 and i + 2 < n and (data[i + 2] == 0):
            ev.append(('TERM', data[i + 1], i))
            i += 3
            continue
        if b in OP2:
            i += 3
            continue
        if b in OP3:
            i += 4
            continue
        if b in OP1:
            i += 2
            continue
        ev.append(('RAW', b, i))
        i += 1
    return ev

def parse_boxes(data):
    """Return list of (offset, text).  One entry per text box (one click)."""
    ev = walk(data)
    boxes = []
    lines = []
    line = []
    box_open = False

    def flush_line():
        nonlocal line
        if line:
            lines.append(''.join(line))
            line = []

    def flush_box():
        nonlocal lines, box_open
        flush_line()
        if lines:
            boxes.append(''.join(lines))
        lines = []
        box_open = False
    for e in ev:
        if e[0] == 'TXT':
            line.append(ct.decode(e[1]))
            box_open = True
        elif e[0] == 'TERM':
            v = e[1]
            if v == 0:
                flush_line()
            elif v == 2:
                flush_box()
            elif v == 4:
                flush_box()
                box_open = True
    flush_box()
    return boxes
