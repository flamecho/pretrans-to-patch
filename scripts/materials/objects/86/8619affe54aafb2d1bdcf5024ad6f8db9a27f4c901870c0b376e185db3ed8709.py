"""遙かなる時空の中で２ (PSP) EEM 剧本提取器  v2
KOEID0.BIN -> CDAR v2 -> het/%02d%04d
EEM 头部/表A/正文B 均以 55 字节密钥 XOR 解密（每块从块首重置相位）。
密钥 = b"(C) KOEI. Copyright KOEI Co.,ltd. All rights reserved.\x00"
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib, re, sys, io
P = 'iso/PSP_GAME/USRDIR/KOEID0.BIN'
ROWS = [l.split('\t') for l in open('names0.txt', encoding='utf-8').read().splitlines()]
_F = open(P, 'rb')
ELF = open('iso/SYSDIR/BOOT.BIN', 'rb').read()
KEY = ELF[1521536 + 84:1521536 + 84 + 55]
FONT_REMAP = {'＄': '！？', '￠': '！！', '￡': '？！'}
APP = _ptp_config.value('app_40f4fa0209')
NAMES = set(APP)
VARMAP = _ptp_config.value('varmap_6fbc495e8b')
TAGRE = re.compile('［([^］]*)］')
var_used = {}

def entry(i):
    idx, name, a, off, size = ROWS[i]
    off = int(off)
    size = int(size)
    _F.seek(off)
    blob = _F.read(max(size, 1))
    if blob[:1] == b'x':
        try:
            return zlib.decompress(blob)
        except Exception:
            return blob
    return blob

def dec(b):
    return bytes((b[i] ^ KEY[i % 55] for i in range(len(b))))

def eem_body(i):
    d = entry(i)
    h = dec(d[8:256])
    chkA, chkB, typ, boff, sizeA, sizeB = struct.unpack_from('<6I', h, 0)
    A = dec(d[boff:boff + sizeA])
    B = dec(d[boff + sizeA:boff + sizeA + sizeB])
    return (A, B, sum(A) & 4294967295 == chkA and sum(B) & 4294967295 == chkB)

def all_idx():
    out = [i for i in range(len(ROWS)) if len(ROWS[i][1]) == 6 and ROWS[i][1].isdigit()]
    return sorted(out, key=lambda i: ROWS[i][1])

def resolve(s):

    def rn(m):
        x = m.group(1)
        return APP.get(x, x)
    s = TAGRE.sub(lambda m: '\x00' + m.group(1) + '\x01', s)
    s = re.sub('\x00呼び名\x01\x00([^\x00\x01]*)\x01', lambda m: APP.get(m.group(1), m.group(1)), s)
    s = s.replace(_ptp_config.value('original_text_80ab455df2'), _ptp_config.value('replacement_text_0ddda76a85')).replace('主人公姓', '高倉').replace('主人公名', '花梨')

    def rep(m):
        t = m.group(1)
        if t in NAMES or t == '呼び名':
            return t
        if t in VARMAP:
            v = VARMAP[t]
            if v.startswith('【'):
                var_used[t] = var_used.get(t, 0) + 1
            return v
        return ''
    s = re.sub('\x00([^\x00\x01]*)\x01', rep, s)
    s = s.replace('\x00', '').replace('\x01', '')
    s = s.replace('｛', '').replace('｝', '')
    for k, v in FONT_REMAP.items():
        s = s.replace(k, v)
    return s

def parse(B):
    out, seg = ([], [])

    def flush():
        if seg:
            t = resolve(''.join(seg)).strip()
            if t:
                out.append(t)
        seg.clear()
    for ln in B.decode('cp932', 'replace').split('\r\n'):
        if ln.startswith('#'):
            continue
        s = ln.strip()
        if not s:
            continue
        m = re.match('^(\\d{4})\\.(.*)$', s)
        if m:
            flush()
            rest = m.group(2)
            if rest and (not rest.startswith('［')):
                seg.append(rest)
            continue
        while True:
            pos = [p for p in (s.find('■'), s.find('▼'), s.find('▽')) if p >= 0]
            if not pos:
                seg.append(s)
                break
            k = min(pos)
            seg.append(s[:k])
            flush()
            s = s[k + 1:]
            if not s.strip():
                break
    flush()
    return out

def main():
    outp = sys.argv[1] if len(sys.argv) > 1 else 'haruka2.txt'
    lines = []
    for i in all_idx():
        A, B, ok = eem_body(i)
        if ok:
            lines.extend(parse(B))
    with io.open(outp, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('lines:', len(lines))
    print('unresolved:', var_used)
if __name__ == '__main__':
    main()
