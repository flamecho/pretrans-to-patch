"""
裏語 薄桜鬼 / 裏語 薄桜鬼 ～暁の調べ～ (PSP) —— event.enc 剧本文本提取
容器: PSP_GAME/USRDIR/UMD.CPK -> event.enc
event.enc: [u32 count][u32 0x18][u32 0x18][count x {u32 size|0x80000000, u32 size2, u32 offset}]
           count 条 .evt；名字表 event/eventFileListTbl.dat（每 64 字节一个路径）

.evt 内文本解码规则（均已用实例验证）:
  R1  2 字节 SJIS(cp932) 正常字符
  R2  0x82 0x40..0x91 = 字库重绘槽 -> 假名 0x82(S+0x60)   (「絶対、生き」后必为 0x8264=て 等)
  R3  [0x02|0x06|0x09|0x0A|0x0E][B] , B in 0xA1..0xDF = 插入假名 0x82B
      (实例: 置い+02C8+くて=置いてなくて / 09A2=いらっしゃい / 0AA D=よろしく / 0E C4=て / 06AA=ありがとう)
分行: 相邻文本段之间，控制块 >12 字节 或 含 00 00 者 = 新的一次点击
"""
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252
KANA_OPS = {2, 6, 9, 10, 14}

def decode_events(data):
    """返回 [(kind, text, rawstart, rawend)]，kind: 1=文本字符, 0=控制字节"""
    out = []
    i, n = (0, len(data))
    while i < n:
        c = data[i]
        if i + 1 < n and LEAD(c):
            t = data[i + 1]
            if TRAIL(t):
                if c == 130 and 64 <= t <= 145:
                    try:
                        out.append((1, bytes([130, t + 96]).decode('cp932'), i, i + 2))
                        i += 2
                        continue
                    except Exception:
                        pass
                try:
                    out.append((1, data[i:i + 2].decode('cp932'), i, i + 2))
                    i += 2
                    continue
                except Exception:
                    pass
        if c in KANA_OPS and i + 1 < n and (161 <= data[i + 1] <= 223):
            out.append((1, bytes([130, data[i + 1]]).decode('cp932'), i, i + 2))
            i += 2
            continue
        out.append((0, '', i, i + 1))
        i += 1
    return out

def messages(toks):
    """把 token 流按规则切成消息行"""
    msgs = []
    cur = []
    gap_bytes = 0
    for kind, ch, s, e in toks:
        if kind == 0:
            gap_bytes += e - s
            continue
        if cur and gap_bytes:
            gap = None
            msgs_last_end = cur[-1][1]
            gap = ''.join((x[2] for x in []))
        cur.append((ch, s))
        gap_bytes = 0
    return msgs

def build_lines(data):
    toks = decode_events(data)
    lines = []
    cur = []
    gap_start = None
    gap_end = None
    has00 = False
    gap_len = 0

    def flush():
        if cur:
            t = ''.join((c for c, _ in cur)).strip()
            if t:
                lines.append(t)
        del cur[:]
    for kind, ch, s, e in toks:
        if kind == 0:
            if not cur:
                continue
            if gap_start is None:
                gap_start = s
            gap_end = e
            gap_len += 1
            if data[s] == 0:
                has00 = True
            continue
        if cur and gap_len:
            if has00 or gap_len > 12:
                flush()
            gap_start = gap_end = None
            has00 = False
            gap_len = 0
        cur.append((ch, s))
    flush()
    return lines

def load_entries(blob):
    n = struct.unpack('<I', blob[:4])[0]
    res = []
    for k in range(n):
        A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
        sz = A & 2147483647
        if not C or sz < 40 or sz > len(blob):
            continue
        res.append((k, C, sz))
    return res

def run(entry_path, outp, label):
    blob = open(entry_path, 'rb').read()
    ents = sorted(load_entries(blob), key=lambda x: x[0])
    lines = []
    for k, C, sz in ents:
        for t in build_lines(blob[C:C + sz]):
            lines.append(t)
    with open(outp, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
    print('%-30s %3d .evt -> %6d 行 / %7d 字' % (label, len(ents), len(lines), sum(map(len, lines))))
    return lines
if __name__ == '__main__':
    L1 = run(_ptp_config.value('input_e7ff461563'), _ptp_config.value('input_2a6c938f82'), '裏語 薄桜鬼')
    L2 = run(_ptp_config.value('input_0d47d7ec87'), _ptp_config.value('input_608da4efcc'), '裏語 薄桜鬼 ～暁の調べ～')
    print()
    print('--- 裏語 薄桜鬼 开头 25 行 ---')
    for x in L1[:25]:
        print('  ', x)
