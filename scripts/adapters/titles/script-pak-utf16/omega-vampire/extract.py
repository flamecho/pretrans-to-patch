"""オメガヴァンパイア: title-specific derived reading extractor."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows
import struct, re

RUBY = re.compile(r'\$\[([^$]*)\$/?[^$]*\$\]')

def clean_ok(s):
    if not s:
        return False
    for c in s:
        o = ord(c)
        if o < 0x20 and c != '\n':
            return False
        if 0xe000 <= o <= 0xf8ff or o in (0xfffd, 0xfeff):
            return False
    return True

def scan(d):
    N = len(d)
    ms, ch = [], []
    for p in range(0x290, N - 4):
        n = struct.unpack('<H', d[p:p + 2])[0]
        if not (1 <= n <= 600) or p + 2 + 2 * n + 2 > N:
            continue
        if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
            continue
        ts = p + 2
        try:
            s = d[ts:ts + 2 * n].decode('utf-16le')
        except Exception:
            continue
        if not clean_ok(s):
            continue
        kind = None
        if ts >= 10 and d[ts - 10:ts - 8] == b'\x21\x03':
            A, B, C = struct.unpack('<3H', d[ts - 8:ts - 2])
            kind = ('m', A, B, C)
        elif ts >= 14 and d[ts - 14:ts - 12] == b'\x24\x01' and d[ts - 10:ts - 8] == b'\x76\x17':
            kind = ('c',)
        if not kind:
            continue
        rec = (ts, ts + 2 * n, kind, s)
        if kind[0] == 'm':
            ms.append(rec)
        else:
            ch.append(rec)
    # 同一位置可能被重叠匹配（串内含 21 03 假头）⇒ 按位置贪心去重
    allrec = sorted(ms + ch)
    keep, end = [], 0
    for ts, te, kind, s in allrec:
        if ts < end:
            continue
        keep.append((ts, te, kind, s))
        end = te
    ms = [r for r in keep if r[2][0] == 'm']
    ch = [r for r in keep if r[2][0] == 'c']
    return ms, ch

def clean(s):
    if s.startswith('`') and '@' in s:
        s = s[s.index('@') + 1:]
    s = RUBY.sub(r'\1', s)
    return s.replace('\n', '').replace('\r', '')

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    data = source.read_bytes()
    if len(data) < 0x294:
        raise ValueError("Source is shorter than this title's SCRIPT.PAK header")
    messages, choices = scan(data)
    items = [(r[0], 0, clean(r[3])) for r in messages]
    items += [(r[0], i + 1, clean(part)) for r in choices for i, part in enumerate(r[3].split("$d"))]
    rows = [t for _, _, t in sorted(items) if t.strip()]
    write_rows(output, rows, audit, messages=len(messages), choice_records=len(choices), complete_opcode_walk=False)

if __name__ == "__main__":
    main()
