raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, os
D = _ptp_config.value('input_7392d79c11')
for fn in ['薔薇に隠されしヴェリテ_全文本.txt', '薔薇に隠されしヴェリテ_資料・システムテキスト.txt']:
    p = os.path.join(D, fn)
    b = open(p, 'rb').read()
    t = b.decode('utf-8-sig')
    lines = t.split('\n')
    print('==', fn)
    print('   bytes=%d  BOM=%s  CR=%d  LF=%d  U+FFFD=%d  lines=%d' % (len(b), b[:3] == b'\xef\xbb\xbf', b.count(b'\r'), b.count(b'\n'), t.count('�'), len(lines)))
    bad = {}
    for c in '$@#%&\\':
        n = t.count(c)
        if n:
            bad[c] = n
    print('   leftover markers:', bad)
    odd = []
    for l in lines:
        for ch in l:
            o = ord(ch)
            if o >= 128 and (not (12288 <= o <= 12543 or 19968 <= o <= 40959 or 65280 <= o <= 65519 or (8208 <= o <= 8240) or (9312 <= o <= 9471) or (o == 8212))):
                if ch not in '\u3000～−―¥':
                    odd.append((l, hex(o)))
                    break
    print('   odd-char lines:', len(odd), odd[:5])
    print('   empty lines:', sum((1 for l in lines[:-1] if not l.strip())))
    ne = [l for l in lines if l]
    if ne:
        print('   max len', max((len(l) for l in ne)), 'avg %.1f' % (sum((len(l) for l in ne)) / len(ne)))
