# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""召しませ浪漫茶房（SIMPLE2000 Vol.98 THE 浪漫茶房 / PS2-JP / SLPM_657.37）全文本提取

链路：ISO9660 → DATA/TML/TMLPACK.PAC（NonComp Pack）→ 306 个 *.TML → 命令流

TML 命令：u32 = 0xFF000000|opcode，参数紧随。正文 JIS X 0208 7bit（+0x80 = EUC-JP）。
  0x01F4 正文一行 [4][u8 len][len]          0x01F5 中央消息（扉文/字幕/旁白块）
  0x012C/0x012E 名札（独立名字窗，丢弃）     0x012D 名字清除
  0x0130 插入主角姓 / 0x0131 插入主角名
  0x01F6 枠内改行（软换行）                  0x01F7 枠終了 = 一次点击
  0x0192/0x0191 选项（首/续）：[4][u8][u32 id][u8 len][len]
"""
import os
import struct
import sys
SURNAME = '甘味'
GIVEN = '千歳'
TEXT, CENTER = (500, 501)
NAME_OPS = (300, 302)
NAME_INS = {304: SURNAME, 305: GIVEN}
CHOICE = (402, 401)
LF, END = (502, 503)
FIXED = {0: 8, 1: 0, 2: 1, 100: 2, 101: 0, 102: 2, 103: 0, 104: 2, 105: 0, 106: 2, 107: 2, 108: 0, 200: 5, 201: 0, 202: 4, 203: 4, 204: 4, 205: 0, 206: 3, 207: 3, 208: 5, 301: 0, 303: 0, 304: 0, 305: 0, 400: 4, 403: 4, 404: 0, 405: 0, 406: 7, 407: 6, 408: 6, 502: 0, 503: 0, 504: 0, 505: 4, 506: 2, 600: 1, 601: 0, 602: 0, 603: 0, 604: 0, 605: 1, 700: 1, 701: 0, 702: 1, 703: 0, 704: 1, 800: 8, 900: 8, 1000: 2, 1001: 1, 1002: 4, 1003: 4, 1004: 0, 1005: 0, 1006: 0, 1007: 0, 1008: 1, 1009: 0, 1010: 0, 1011: 8, 1012: 0, 1013: 2, 1014: 4, 1015: 0, 1016: 8, 1017: 0, 1018: 3, 1019: 2, 1020: 1, 1021: 2}
ALL = set(FIXED) | {TEXT, CENTER} | set(NAME_OPS) | set(NAME_INS) | set(CHOICE)

def jis(buf):
    try:
        return bytes((b + 128 for b in buf)).decode('euc_jp')
    except Exception:
        return None

def isop(b, i):
    if i + 4 > len(b):
        return None
    w, = struct.unpack_from('<I', b, i)
    if w >> 16 != 65280:
        return None
    op = w & 65535
    return op if op in ALL else None

def tml_boxes(b):
    """→ [str]：一次点击 = 一行；同框软换行合并；中央消息块单独成行；选项各成一行"""
    out, cur = ([], [])
    mode = [None]
    i, n = (0, len(b))

    def flush():
        if cur:
            t = ''.join(cur).strip('\u3000 ')
            if t:
                out.append(t)
            cur.clear()
        mode[0] = None
    while i < n:
        op = isop(b, i)
        if op is None:
            if b[i:i + 4] == b'\x00\x00\x00\x00':
                j = i
                while j < n and b[j] == 0:
                    j += 1
                i = j
                continue
            if mode[0] == 'center':
                flush()
            i += 1
            continue
        if op in (TEXT, CENTER):
            if i + 5 > n:
                break
            L = b[i + 4]
            if i + 5 + L > n:
                i += 1
                continue
            s = jis(b[i + 5:i + 5 + L])
            if s is None:
                i += 1
                continue
            tag = 'text' if op == TEXT else 'center'
            if mode[0] is not None and mode[0] != tag:
                flush()
            mode[0] = tag
            cur.append(s)
            i += 5 + L
            continue
        if op in NAME_INS:
            cur.append(NAME_INS[op])
            i += 4
            continue
        if op in CHOICE:
            if i + 10 > n:
                break
            L = b[i + 9]
            if i + 10 + L > n:
                i += 1
                continue
            s = jis(b[i + 10:i + 10 + L])
            if s is None:
                i += 1
                continue
            flush()
            out.append(s)
            i += 10 + L
            continue
        if op in NAME_OPS:
            if i + 6 > n:
                break
            L = b[i + 5]
            i += 6 + L
            continue
        if op == LF:
            i += 4
            continue
        if op == END:
            flush()
            i += 4
            continue
        a = FIXED.get(op)
        if a is None:
            i += 1
            continue
        if i + 4 + a > n:
            break
        if mode[0] == 'center':
            flush()
        i += 4 + a
    flush()
    return out

def read_pack(path):
    d = open(path, 'rb').read()
    cnt, = struct.unpack_from('<I', d, 8)
    off, ents = (24 + cnt * 32, [])
    for i in range(cnt):
        o = 24 + i * 32
        nm = d[o:o + 16].split(b'\x00')[0].decode('cp932')
        sz, = struct.unpack_from('<I', d, o + 16)
        ents.append((nm, off, sz))
        off += sz
    return (d, ents)

def main():
    pac = sys.argv[1] if len(sys.argv) > 1 else __import__('os').environ.get('PRETRANS_PATH_B5FC704E2598', 'input/TMLPACK.PAC')
    out = sys.argv[2] if len(sys.argv) > 2 else __import__('os').environ.get('PRETRANS_PATH_5CCB5A69C46C', 'input/[PS2-JP]召しませ浪漫茶房.txt')
    d, ents = read_pack(pac)
    blob = b''.join((d[o:o + s] for nm, o, s in ents))
    lines = tml_boxes(blob)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('files', len(ents), 'lines', len(lines), 'chars', sum((len(x) for x in lines)))
if __name__ == '__main__':
    main()
