raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, collections, re
sys.path.insert(0, _ptp_config.value('input_d183dc727a'))
from malie_extract import parse_exec
P = parse_exec(open('dump/mem.bin', 'rb').read()[4926552:])
vIdx, STRT = (P['vIdx'], P['STRT'])
S = [STRT[o:o + l].decode('utf-16-le', 'replace') for o, l in vIdx]
print('strings', len(S))
ids = collections.Counter()
for s in S:
    for m in re.finditer('\x07\x0c(.)', s):
        ids[ord(m.group(1))] += 1
print('macro 07 0C ids:', ids)
cc = collections.Counter()
for s in S:
    i = 0
    while i < len(s):
        if s[i] == '\x07':
            cc['07%02x' % ord(s[i + 1]) if i + 1 < len(s) else '07'] += 1
            i += 2
            if i <= len(s) and i - 1 < len(s) and (s[i - 1] == '\x07') and (i < len(s)) and (ord(s[i - 1]) == 7) and s[i - 1:i]:
                pass
            if i < len(s) and s[i] == '\x00':
                cc['nul'] += 1
        else:
            o = ord(s[i])
            if o < 32:
                cc['%02x' % o] += 1
            i += 1
print('ctrl:', cc.most_common(20))
for w in ['遠野', '梓', '아']:
    hits = [k for k, s in enumerate(S) if w in s]
    print(w, 'hits', len(hits), [S[k][:40] for k in hits[:3]])
