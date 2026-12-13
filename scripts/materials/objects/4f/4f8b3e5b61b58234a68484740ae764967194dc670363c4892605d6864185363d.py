raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, re
sys.path.insert(0, _ptp_config.value('input_238f2f68c7'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_41cc5d3a2b'))

def get(i):
    raw = c.raw(i)
    return zlib.decompress(raw) if raw[0] == 120 else raw
for idx in (728, 1950, 1428):
    b = get(idx)
    s = b[8:].decode('utf-16-le', errors='ignore')
    print(f'=== entry {idx}: {len(b)}B')
    for m in list(re.finditer('[\\u4e00-\\u9fff]{2,}', s))[:10]:
        print('   kanji-run @%d:' % m.start(), repr(m.group()))
    for m in list(re.finditer('[\\ue040-\\ueaa4]{3,}', s))[:6]:
        print('   pua-run @%d:' % m.start(), ' '.join(('%04x' % ord(ch) for ch in m.group()[:12])))
