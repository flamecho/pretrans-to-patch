raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, collections, json
JIS = []
for k1 in range(33, 127):
    for k2 in range(33, 127):
        try:
            JIS.append(bytes([k1 + 128, k2 + 128]).decode('euc_jp'))
        except Exception:
            pass
NAME = 'リンカ'
LOWSHIFT = 143
LOWIDX = {}
EXC = _ptp_config.value('exc_ca574bcfbe')

def ch(code):
    if code == 65534:
        return ''
    if code == 65510:
        return NAME
    if code >= 65280:
        return ''
    if code in EXC:
        return EXC[code]
    if code in LOWIDX:
        i = LOWIDX[code]
        return JIS[i]
    if code < 491:
        i = code if code < LOWSHIFT else code + 1
    else:
        i = code + 33
    return JIS[i] if 0 <= i < len(JIS) else '?%x' % code
if __name__ == '__main__':
    freq = collections.Counter()
    for f in glob.glob(_ptp_config.value('input_d50a54625a')):
        d = open(f, 'rb').read()
        i = 0
        while i < len(d) - 8:
            if d[i + 1] == 255 and d[i] in (149, 186):
                ln = struct.unpack_from('<H', d, i + 2)[0]
                c = struct.unpack_from('<H', d, i + 6)[0]
                if 0 < c <= 400 and ln == c + 1:
                    for k in range(c):
                        freq[struct.unpack_from('<H', d, i + 8 + k * 2)[0]] += 1
                    i += 8 + c * 2
                    continue
            i += 1
    rows = [(code, ch(code), freq[code]) for code in sorted(freq)]
    with open(_ptp_config.value('input_a56f03eb83'), 'w', encoding='utf-8') as fp:
        for code, c, n in rows:
            fp.write('%04x\t%s\t%d\n' % (code, c, n))
    print('table rows', len(rows))
