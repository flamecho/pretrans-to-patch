"""Definitive 遥か Ultimate decoder.
Core kana via JIS offset; control codes handled; kanji via cp932.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
pos = {}
for hi in list(range(129, 160)) + list(range(224, 235)):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except Exception:
            continue
        if len(ch) != 1:
            continue
        try:
            b = ch.encode('iso2022_jp')
        except Exception:
            continue
        i = b.find(b'\x1b$B')
        if i < 0:
            continue
        body = b[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
GP = {p + 1: c for p, c in pos.items()}
OFF = {}
OFF[14] = 270
OFF[15] = 271
OFF[16] = 272
OFF[17] = 273
OFF[18] = 274
for c in range(19, 32):
    OFF[c] = 274
for c in range(33, 87):
    OFF[c] = 273
OFF[87] = 274
OFF[88] = 276
OFF[89] = 276
TABLE = {}
for c, o in OFF.items():
    TABLE[c] = GP.get(c + o, None)
SPECIAL = {5: '～', 6: '、', 10: '、', 12: 'ー', 13: '…'}
DROP = {1, 2, 3, 4, 7, 8, 9, 32}
if __name__ == '__main__':
    msgs = pickle.load(open(_ptp_config.value('input_7de118542f'), 'rb'))
    unknown = {}

    def dec(b):
        out = []
        m = 0
        while m < len(b):
            x = b[m]
            if 129 <= x <= 159 or 224 <= x <= 239:
                try:
                    out.append(b[m:m + 2].decode('cp932'))
                except Exception:
                    out.append('?')
                m += 2
                continue
            if x in DROP:
                m += 1
                continue
            if x in SPECIAL:
                out.append(SPECIAL[x])
                m += 1
                continue
            if x in TABLE and TABLE[x]:
                out.append(TABLE[x])
                m += 1
                continue
            unknown[x] = unknown.get(x, 0) + 1
            out.append('{%02x}' % x)
            m += 1
        return ''.join(out)
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    shown = 0
    for mid, b in msgs:
        s = dec(b)
        if len(s) < 6:
            continue
        print(s)
        shown += 1
        if shown >= n:
            break
    print('--- unknown codes:', sorted((('%02x' % k, v) for k, v in unknown.items())))
    print('--- table:')
    for c in sorted(TABLE):
        print('  0x%02x %s' % (c, TABLE[c]))
