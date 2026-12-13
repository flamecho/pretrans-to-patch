"""严格版：按字节扫描 + 白名单字符集，检查消息/选项数量与残留。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, collections
d = open(_ptp_config.value('input_65e0752907'), 'rb').read()
N = len(d)
ALLOW_EXTRA = set('…─―‐？！、。・「」『』（）【】〈〉《》〔〕ー～〜：；％＃＆＊＋－／＼＠＄￥')

def ok_char(c):
    o = ord(c)
    if 32 <= o <= 126:
        return True
    if 12288 <= o <= 12543 or 19968 <= o <= 40959 or 65281 <= o <= 65376 or (65504 <= o <= 65509):
        return True
    if 8208 <= o <= 8240 or o in (8251, 8544, 8594, 9632, 9633, 9733, 9734, 9834, 9835, 215, 183):
        return True
    return c in ALLOW_EXTRA

def valid(s):
    if not s:
        return False
    return all((ok_char(c) for c in s))

def scan():
    ms, ch = ([], [])
    for p in range(656, N - 4):
        n = struct.unpack('<H', d[p:p + 2])[0]
        if not 1 <= n <= 600 or p + 2 + 2 * n + 2 > N:
            continue
        if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
            continue
        ts = p + 2
        try:
            s = d[ts:ts + 2 * n].decode('utf-16le')
        except Exception:
            continue
        if not valid(s):
            continue
        if ts - 10 >= 0 and d[ts - 10:ts - 8] == b'!\x03':
            A, B, C = struct.unpack('<3H', d[ts - 8:ts - 2])
            ms.append((ts, A, B, C, n, s))
        elif b'v\x17' in d[max(0, ts - 14):ts - 2] and b'$\x01' in d[max(0, ts - 14):ts - 2]:
            ch.append((ts, n, s))
    return (ms, ch)
ms, ch = scan()
print('msgs', len(ms), 'choices', len(ch))
print('choice with $d', sum((1 for x in ch if '$d' in x[2])))
print('choice no $d', [x[2][:40] for x in ch if '$d' not in x[2]][:5])
print('maxlen', max((x[4] for x in ms)))
print('len>150', sum((1 for x in ms if x[4] > 150)))
dup = collections.Counter((x[0] for x in ms))
print('dup ts', [k for k, v in dup.items() if v > 1][:3])
print('--- samples ---')
for x in ms[:3]:
    print(hex(x[0]), x[1:4], repr(x[5][:40]))
for x in ms[-3:]:
    print(hex(x[0]), x[1:4], repr(x[5][:40]))
