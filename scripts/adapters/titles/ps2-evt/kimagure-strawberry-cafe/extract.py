"""きまぐれストロベリーカフェ: title-specific derived reading extractor."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows
import os, glob

F0F = {0: '水原', 1: '町谷', 2: '猪口', 3: '葛城', 4: '千頭'}

HERO_SURNAME = '水原'

HERO_GIVEN = '苺'

def scan(d):
    out = []
    i, n = 0, len(d)
    while i < n - 3:
        if d[i] == 0x0c:
            L = d[i + 1]
            if 2 <= L <= 0x80 and i + 2 + L <= n:
                s = d[i + 2:i + 2 + L]
                if s[-1] == 0 and all(b >= 0x20 for b in s[:-1]):
                    try:
                        t = s[:-1].decode('cp932')
                    except UnicodeDecodeError:
                        t = None
                    if t is not None:
                        out.append((i, i + 2 + L, t))
                        i += 2 + L
                        continue
        i += 1
    return out

def macros_in(gap):
    """返回间隔内的人名宏序列 [(kind, arg)]，只认紧贴下一条文本记录者"""
    res = []
    i, n = 0, len(gap)
    while i < n:
        b = gap[i]
        # 宏必须紧接在「上一条文本的 NUL」或「框内改行 0x10」之后，且后随文本记录 0x0c
        ok_prev = (i == 0) or (gap[i - 1] in (0x00, 0x10, 0x0d, 0x0e, 0x0f))
        at_end = i == n - 1
        nxt = gap[i + 1] if i + 1 < n else 0x0c
        if not ok_prev:
            i += 1
            continue
        if b == 0x0e and (at_end or nxt == 0x0c):
            res.append(('given', None)); i += 1; continue
        if b == 0x0d and (at_end or nxt in (0x0c, 0x0e)):
            res.append(('surname', None)); i += 1; continue
        if b == 0x0f and i + 1 < n and gap[i + 1] <= 4 and (i + 1 == n - 1 or gap[i + 2] == 0x0c):
            res.append(('f0f', gap[i + 1])); i += 2; continue
        i += 1
    return res

def expand(ms):
    out = []
    for kind, arg in ms:
        if kind == 'f0f':
            out.append(F0F.get(arg, ''))
        elif kind == 'given':
            out.append(HERO_GIVEN)
        else:
            out.append(HERO_SURNAME)
    return ''.join(out)

def extract(path):
    d = open(path, 'rb').read()
    base = os.path.basename(path)
    recs = scan(d)
    boxes, cur = [], None
    prev = 0
    plate = ''          # 当前框名札
    last_other = ''     # 最近的非主角名札
    for k, (a, b, t) in enumerate(recs):
        gap = d[prev:a] if k else d[:a]
        is_name = gap[-2:] == b'\x02\x03' or (gap[-1:] == b'\x03' and t == '梨香')
        if is_name:
            plate = t
            if t != '栗田':
                last_other = t
            prev = b
            continue
        newbox = gap[-3:-2] == b'\x19'
        ms = macros_in(gap)
        pre = expand(ms) if ms else ''
        if newbox or cur is None:
            if cur is not None:
                boxes.append(''.join(cur))
            cur = [pre, t] if pre else [t]
            plate = ''
        else:
            if pre:
                cur.append(pre)
            cur.append(t)
        prev = b
    if cur is not None:
        boxes.append(''.join(cur))
    return [x for x in boxes if x.strip()]

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    files = sorted(source.glob("EVT/*/*.EVT")) + sorted(source.glob("TALK/*.EVT"))
    if not files:
        raise ValueError("Expected extracted PS2 DATA/EVT and DATA/TALK trees")
    rows = [row for file in files for row in extract(str(file))]
    write_rows(output, rows, audit, evt_files=len(files), complete_opcode_walk=False)

if __name__ == "__main__":
    main()
