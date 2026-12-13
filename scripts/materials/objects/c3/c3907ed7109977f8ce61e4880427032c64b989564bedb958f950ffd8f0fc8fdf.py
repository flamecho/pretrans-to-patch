raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re
root = _ptp_config.value('input_9c46f5df5c')
ka16 = re.compile(b'(\\x42\\x30\\x44\\x30\\x46\\x30\\x48\\x30\\x4a\\x30)')
kat16 = re.compile(b'(\\xa2\\x30\\xa4\\x30\\xa6\\x30\\xa8\\x30\\xaa\\x30)')
sjis_ka = re.compile(b'(\\x82\\x40\\x82\\x41\\x82\\x42\\x82\\x43\\x82\\x44)')
hira = range(12354, 12439)

def jp_density(b):
    try:
        s = b.decode('utf-16-le')
    except:
        s = ''
    if not s:
        return 0
    c = sum((1 for ch in s if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿'))
    return c / max(1, len(s))
hits = []
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        try:
            sz = os.path.getsize(p)
        except:
            continue
        if sz < 8:
            continue
        d = open(p, 'rb').read(min(sz, 200000))
        if ka16.search(d) or kat16.search(d) or sjis_ka.search(d):
            hits.append(('SIG', f, p, sz))
        dens = jp_density(d[:8000])
        if dens > 0.3 and sz > 16:
            hits.append(('JP%.2f' % dens, f, p, sz))
print('=== charmap/readable-jp hits ===')
for h in hits[:60]:
    print(h)
print('total', len(hits))
