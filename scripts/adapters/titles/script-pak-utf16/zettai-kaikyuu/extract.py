"""絶対階級学園 ～Eden with roses and phantasm～: title-specific derived reading extractor."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows
import struct, re

SURNAME, GIVEN = '藤枝', 'ネリ'

LABEL_END = 0x8049

RUBY = re.compile(r'\$\[([^\]$]*)(?:\$/[^\]]*)?\]')

def recs(d):
    out = []
    i, L = 0x10f4, len(d)
    while i < L - 14:
        op = struct.unpack_from('<H', d, i)[0]
        if op == 0x0321:
            X, Y, Z, n = struct.unpack_from('<HHHH', d, i + 2)
            t = i + 10
            if 0 < n < 3000 and t + 2 * n + 6 <= L and d[t + 2 * n:t + 2 * n + 2] == b'\x00\x00' \
                    and d[t + 2 * n + 2:t + 2 * n + 4] in (b'\x0b\x00', b'\x03\x00'):
                try:
                    s = d[t:t + 2 * n].decode('utf-16-le')
                except UnicodeDecodeError:
                    s = None
                if s and all(ord(c) >= 0x20 for c in s):
                    out.append(['m', i, s])
                    i = t + 2 * n + 6
                    continue
        elif op == 0x0124:
            A, B, C, D2, E, n = struct.unpack_from('<HHHHHH', d, i + 2)
            t = i + 14
            # 选项记录指纹：B 恒为 0x177d、E >= 0x4000（实测 77 条全中；其它位置无此组合）
            if B == 0x177d and E >= 0x4000 and 0 < n < 3000 and t + 2 * n + 2 <= L \
                    and d[t + 2 * n:t + 2 * n + 2] == b'\x00\x00':
                try:
                    s = d[t:t + 2 * n].decode('utf-16-le')
                except UnicodeDecodeError:
                    s = None
                if s and all(ord(c) >= 0x20 for c in s):
                    out.append(['c', i, s])
                    i = t + 2 * n + 2
                    continue
        i += 2
    return out

def clean(s):
    if s.startswith('`'):
        j = s.find('@')
        s = s[j + 1:] if 0 < j <= 24 else s[1:]
    elif '@' in s[:24] and not any(c in s[:s.find('@')] for c in '「」『』、。！？…'):
        s = s[s.find('@') + 1:]
    s = RUBY.sub(lambda m: m.group(1), s)
    s = s.replace('$d', '').replace('$N', '').replace('$n', '')
    s = s.replace('$2', SURNAME).replace('$3', GIVEN)
    s = s.replace('$', '').replace('[', '').replace(']', '')
    return s.replace('\u00a0', '\u3000').strip()

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    data = source.read_bytes()
    if len(data) < 0x1104:
        raise ValueError("Source is shorter than this edition's fixed scan start")
    records = recs(data)
    rows = []
    labels = 0
    for kind, offset, value in records:
        if kind == "m" and offset < LABEL_END and re.fullmatch(r"[０-９]{1,6}", value):
            labels += 1
            continue
        for part in (value.split("$d") if kind == "c" else [value]):
            visible = clean(part)
            if visible:
                rows.append(visible)
    write_rows(output, rows, audit, records=len(records), skipped_numeric_labels=labels, complete_opcode_walk=False)

if __name__ == "__main__":
    main()
