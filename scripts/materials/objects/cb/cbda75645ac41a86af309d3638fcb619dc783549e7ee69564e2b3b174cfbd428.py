# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Musketeer (PSP/5pb) `.evb` -> text.

A text box ends at `0A 00` (one box = one player click = one output line).
Inside a box, `0A` is a soft line break (merged) and `FE xx` / other
non-character bytes are inline commands (skipped).

Box start = a character whose immediately preceding byte is a print command:
  * `FE <op>`       with op in TEXT_OPS          (original rule), OR
  * `<any> <b>`     with b in PRE = {00,02,1F}   (rule added 2026-10-14;
      such boxes were missed before, e.g. `07 18 00 <text>`).
  The start char must be followed by another character or by `0A 00`,
  which rejects false starts inside `FE FF <u16>` command payloads.
"""
import sys
import os
import glob
import collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import musketeer_charset as M
TEXT_OPS = {0, 2, 19, 21, 29, 30, 36, 37, 39, 41, 43, 48, 52, 54, 55, 56, 57, 58, 59, 61, 62, 63, 69, 72, 75, 76, 77, 78, 79, 80, 81, 82, 83, 85, 87, 88, 89, 90, 95, 128, 129, 130, 132, 135, 136, 139, 140, 192, 194}
PRE = {0, 2, 31}
SEP_TERM = {(251, 255), (254, 255)}
NAME_MACRO = (29, 0)
PROTAGONIST_NAME = 'ダルタニアン'
UNRESOLVED = '〔未解析〕'

def _is_junk(text):
    """reject 1-3 char pure-kanji 'boxes' -- they come from data/table records
    (e.g. `<u16> 0A 00`) mistaken for text; every real line here has kana or
    punctuation."""
    if len(text) < 1 or len(text) > 3:
        return False
    return all(('一' <= ch <= '鿿' or ch == '々' for ch in text))

def _lead(b):
    return 129 <= b <= 159

def _is_start(data, i, n):
    """data[i] is a lead byte; decide whether a text box starts here."""
    p = data[i - 1]
    if i >= 2 and data[i - 2] == 254 and (p in TEXT_OPS):
        return True
    if p in PRE:
        if i + 2 < n and _lead(data[i + 2]):
            return True
        if i + 3 < n and data[i + 2] == 10 and (data[i + 3] == 0):
            return True
    return False

def scan(data):
    """yield the raw char-run (bytes, incl. internal 0x0A) of each text box."""
    n = len(data)
    out = []
    i = 1
    while i < n - 1:
        if _lead(data[i]) and _is_start(data, i, n):
            j = i
            closed = False
            while j < n - 1:
                if data[j] == 10 and data[j + 1] == 0:
                    closed = True
                    break
                if (data[j], data[j + 1]) in SEP_TERM:
                    closed = True
                    break
                if data[j] == 254:
                    j += 2
                    continue
                if _lead(data[j]):
                    j += 2
                    continue
                j += 1
            if closed and j > i:
                st = i - 2 if i >= 2 and (data[i - 2], data[i - 1]) == NAME_MACRO else i
                out.append(bytes(data[st:j]))
                i = j + 2
                continue
        i += 1
    return out

def decode(buf, name=None):
    """decode one box -> (text, unresolved_count).  Internal 0x0A merged."""
    if name is None:
        name = PROTAGONIST_NAME
    s = []
    unknown = 0
    q, n = (0, len(buf))
    while q < n:
        if buf[q] == NAME_MACRO[0] and q + 1 < n and (buf[q + 1] == NAME_MACRO[1]):
            s.append(name)
            q += 2
            continue
        if buf[q] == 10:
            q += 1
            continue
        if _lead(buf[q]) and q + 1 < n:
            code = buf[q] << 8 | buf[q + 1]
            q += 2
            ch = M.decode_char(code)
            if ch is None:
                if M.is_effect(code):
                    continue
                unknown += 1
                s.append(UNRESOLVED)
            else:
                s.append(ch)
            continue
        q += 1
    return (''.join(s).strip(), unknown)

def main():
    srcdir = sys.argv[1] if len(sys.argv) > 1 else 'ca000'
    dst = sys.argv[2]
    name = sys.argv[3] if len(sys.argv) > 3 else PROTAGONIST_NAME
    files = sorted(glob.glob(os.path.join(srcdir, 'ev*.evb')))
    seen = set()
    rows = []
    unknown = collections.Counter()
    for f in files:
        for buf in scan(open(f, 'rb').read()):
            text, unk = decode(buf, name)
            if not text or text in seen or _is_junk(text):
                continue
            seen.add(text)
            rows.append(text)
            unknown[unk] += 0
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as w:
        w.write('\n'.join(rows) + '\n')
    print('files', len(files), 'lines', len(rows), 'chars', sum((len(x) for x in rows)), 'unresolved', sum((x.count(UNRESOLVED) for x in rows)))
if __name__ == '__main__':
    main()
