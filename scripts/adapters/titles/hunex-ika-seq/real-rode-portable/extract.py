"""Real Rode Portable: HFU2 message/choice reading view."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows
import struct

HERO = 'ニィナ'

NAME_OP, SPEECH_OP, NARR_OP, CHOICE_OP = 0x3E, 0x3C, 0x44, 0x41

HERO_MACRO = '\uff20'

def parse_container(d):
    assert d[:4] == b'HFU2', 'not HFU2'
    cnt = struct.unpack_from('<I', d, 4)[0]
    ents = [struct.unpack_from('<IIII', d, 0x10 + i * 16) for i in range(cnt)]
    return cnt, ents

def strrec(d, i, N):
    """i 指向 0x5C；返回 (text, total_len) 或 None"""
    if i + 2 > N or d[i] != 0x5C:
        return None
    ln = d[i + 1]
    if ln < 4 or i + ln > N or d[i + ln - 2:i + ln] != b'\x00\x00':
        return None
    try:
        return d[i + 2:i + ln - 2].decode('cp932'), ln
    except UnicodeDecodeError:
        return None

def extract(d):
    N = len(d)
    out = []
    i = 0x4000
    while i < N - 8:
        if d[i] == 0x26 and d[i + 2] == 0x24 and d[i + 4] == 0x5C:
            op, n = d[i + 1], d[i + 3]
            ok = (op in (NAME_OP, SPEECH_OP, NARR_OP) and n == 0x01) or (op == CHOICE_OP and n == 0x04)
            if ok:
                r = strrec(d, i + 4, N)
                if r:
                    out.append((i, op, r[0]))
                    i += 4 + r[1]
                    continue
        i += 1
    return out

def to_lines(recs):
    lines = []
    for off, op, s in recs:
        if op == NAME_OP:
            continue
        t = s.replace('@n', '')                       # 软换行合并
        t = t.replace(HERO_MACRO, HERO)               # 主人公名宏
        if t.endswith('」') and not t.startswith('「'):
            t = '「' + t                               # 引擎自动补的开引号（0x3C 一律；0x44 仅 3 处作者手误）
        lines.append(t)
    return lines

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    data = source.read_bytes()
    if len(data) < 16 or data[:4] != b"HFU2":
        raise ValueError("Expected Real Rode HFU2 script.bin")
    count = struct.unpack_from("<I", data, 4)[0]
    if 16 + count * 16 > len(data):
        raise ValueError("Truncated HFU2 entry table")
    _, entries = parse_container(data)
    if any(off + size > len(data) for off, size, _, _ in entries):
        raise ValueError("HFU2 member outside source")
    records = extract(data)
    write_rows(output, to_lines(records), audit, title="Real Rode Portable", source_sha256=__import__("hashlib").sha256(data).hexdigest(),
               container_blocks=count, text_records=len(records), complete_opcode_walk=False)

if __name__ == "__main__":
    main()
