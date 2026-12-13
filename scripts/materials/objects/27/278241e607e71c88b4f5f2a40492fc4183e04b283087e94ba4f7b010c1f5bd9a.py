"""裏語 薄桜鬼 / 裏語 薄桜鬼 ～暁の調べ～ —— event.enc 文本提取（PSP, Design Factory/Zerodiv）"""
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys

def LEAD(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def TRAIL(c):
    return 64 <= c <= 126 or 128 <= c <= 252
KANA = lambda ch: 'ぁ' <= ch <= 'ゖ' or 'ァ' <= ch <= 'ヺ'
JP = lambda ch: '\u3000' <= ch <= 'ヿ' or '一' <= ch <= '鿿' or '！' <= ch <= '｠'

def load_names(path):
    raw = open(path, 'rb').read()
    return [raw[i:i + 64].rstrip(b' ').decode('latin1') for i in range(0, len(raw), 64)]

def entries(blob):
    n = struct.unpack('<I', blob[:4])[0]
    out = []
    for k in range(n):
        A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
        sz = A & 2147483647
        if not C or sz < 40:
            continue
        if sz > len(blob):
            continue
        out.append((k, C, sz))
    return out

def runs_of(data):
    res = []
    i = 0
    n = len(data)
    while i < n - 1:
        if LEAD(data[i]) and TRAIL(data[i + 1]):
            s = i
            while i < n - 1 and LEAD(data[i]) and TRAIL(data[i + 1]):
                i += 2
            res.append((s, i))
        else:
            i += 1
    return res

def extract(data):
    keep = []
    for s, e in runs_of(data):
        if e - s < 2:
            continue
        t = data[s:e].decode('cp932', 'replace')
        if e - s >= 4 or (len(t) == 1 and KANA(t)):
            if any((JP(c) for c in t)):
                keep.append((s, e, t))
    msgs = []
    cur = []
    prev = None
    for s, e, t in keep:
        if prev is not None and s - prev > 12:
            msgs.append(''.join(cur))
            cur = []
        cur.append(t)
        prev = e
    if cur:
        msgs.append(''.join(cur))
    return msgs

def main(entry, namesf, outp, label):
    blob = open(entry, 'rb').read()
    names = load_names(namesf)
    ents = entries(blob)
    lines = []
    for k, C, sz in ents:
        for m in extract(blob[C:C + sz]):
            m = m.strip()
            if m:
                lines.append(m)
    open(outp, 'wb').write(b'\xef\xbb\xbf' + ('\n'.join(lines) + '\n').encode('utf-8'))
    print('%s: %d .evt -> %d lines / %d chars' % (label, len(ents), len(lines), sum(map(len, lines))))
    return lines
if __name__ == '__main__':
    L1 = main(_ptp_config.value('input_e8364b25a4'), _ptp_config.value('input_8b1dda58a0'), _ptp_config.value('input_f8be81b5cf'), 'game1')
    L2 = main(_ptp_config.value('input_13df5852bb'), _ptp_config.value('input_63da5b2e4c'), _ptp_config.value('input_38a3ceea03'), 'game2')
    print('--- g1 head 30 ---')
    for x in L1[:30]:
        print('  ', x)
    print('--- g1 lines 40-70 ---')
    for x in L1[40:70]:
        print('  ', x)
