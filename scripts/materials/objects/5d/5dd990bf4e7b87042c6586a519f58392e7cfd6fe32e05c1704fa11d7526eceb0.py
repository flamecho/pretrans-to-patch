"""最终提取 v7:
 - 干净支持集(来自 table.enc/TextData/book.dat/defNpc/termItem/staffList 等纯 SJIS 文件)
 - 解码 R1+R2+R3; 分段 00/长字节码; 质量过滤(全部字在干净支持集)
 - 输出 2 个 dialogue + table 文本
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections, os
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252
OPS = {2, 6, 9, 10, 14}

def sjis_runs(d, minlen=2):
    out = []
    i = 0
    while i < len(d) - 1:
        if LEAD(d[i]) and TRAIL(d[i + 1]):
            j = i
            ch = []
            while j < len(d) - 1 and LEAD(d[j]) and TRAIL(d[j + 1]):
                try:
                    ch.append(d[j:j + 2].decode('cp932'))
                except Exception:
                    break
                j += 2
            t = ''.join(ch)
            if len(t) >= minlen:
                out.append(t)
            i = max(j, i + 1)
        else:
            i += 1
    return out
CLEAN = collections.Counter()
clean_files = ['out1/table.enc', 'out2/table.enc', 'out1/text/TextData.bin', 'out1/text/TextDataEx.bin', 'out2/text/TextData.bin', 'out2/text/TextDataEx.bin', 'out1/book.dat', 'out2/book.dat', 'out1/defNpc.dat', 'out2/defNpc.dat', 'out1/termItem.dat', 'out1/staffList.dat', 'out1/npc_album.dat', 'out1/defParty.dat', 'out0/event/tutorial.dat', 'out1/event/tutorial.dat', 'out2/event/tutorial.dat', 'out1/event/eventFileListTbl.dat', 'out1/event/eve_flag.h']
for p in clean_files:
    if not os.path.exists(p):
        continue
    d = open(p, 'rb').read()
    for t in sjis_runs(d, 2):
        for ch in t:
            CLEAN[ch] += 1
SUPPORT = set(CLEAN)
SUPPORT |= set('、。「」『』？！ー…・（）【】「 」\u3000\n0123456789０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺabcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ%＋－×÷＝:；/')
print('干净支持集字数:', len(SUPPORT))

def decode(data):
    out = []
    i = 0
    n = len(data)
    while i < n:
        c = data[i]
        if c == 0:
            out.append((2, None, i))
            i += 1
            continue
        if i + 1 < n and LEAD(c):
            t = data[i + 1]
            if TRAIL(t):
                if c == 130 and 64 <= t <= 145:
                    try:
                        out.append((1, bytes([130, t + 96]).decode('cp932'), i))
                        i += 2
                        continue
                    except Exception:
                        pass
                try:
                    out.append((1, data[i:i + 2].decode('cp932'), i))
                    i += 2
                    continue
                except Exception:
                    pass
        if c in OPS and i + 1 < n and (161 <= data[i + 1] <= 223):
            try:
                out.append((1, bytes([130, data[i + 1]]).decode('cp932'), i))
                i += 2
                continue
            except Exception:
                pass
        out.append((0, c, i))
        i += 1
    return out

def isjp(ch):
    o = ord(ch)
    return 12353 <= o <= 12543 or 19968 <= o <= 40959 or 12289 <= o <= 12351 or (65281 <= o <= 65376) or (o in (8230, 12288, 8213, 8216, 8217, 8220, 8221, 12316))

def quality(t):
    if len(t) < 2:
        return False
    if not any((isjp(c) for c in t)):
        return False
    if not any((12353 <= ord(c) <= 12439 for c in t)):
        return False
    bad = sum((1 for c in t if c not in SUPPORT))
    return bad / max(1, len(t)) <= 0.05

def build_lines(data):
    toks = decode(data)
    lines = []
    cur = []
    gap = 0

    def flush():
        if cur:
            t = ''.join(cur).strip()
            if t and quality(t):
                lines.append(t)
        del cur[:]
    for k, ch, pos in toks:
        if k == 2:
            flush()
            gap = 0
            continue
        if k == 0:
            if cur:
                gap += 1
            continue
        if cur and gap >= 8:
            flush()
        gap = 0
        cur.append(ch)
    flush()
    return lines

def load(path):
    blob = open(path, 'rb').read()
    n = struct.unpack('<I', blob[:4])[0]
    ents = []
    for k in range(n):
        A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
        sz = A & 2147483647
        if C and 40 <= sz <= len(blob):
            ents.append((k, C, sz))
    return (blob, ents)

def go(src, outp, label, show=0):
    blob, ents = load(src)
    lines = []
    for k, C, sz in ents:
        lines += build_lines(blob[C:C + sz])
    with open(outp, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write(('\n'.join(lines) + '\n').encode('utf-8'))
    print('%-20s -> %6d 行 / %6d 字' % (label, len(lines), sum(map(len, lines))))
    for x in lines[:show]:
        print('   ', x)
    return lines
if __name__ == '__main__':
    L1 = go('out1/event.enc', _ptp_config.value('input_4c0c1adc1e'), '裏語 薄桜鬼', 90)
    L2 = go('out2/event.enc', _ptp_config.value('input_62f3584af5'), '暁の調べ', 30)
