raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, re, collections
sys.path.insert(0, _ptp_config.value('input_10ff819121'))
from malie_extract import parse_exec, decode_boxes
P = parse_exec(open('dump/mem.bin', 'rb').read()[4926552:])
vIdx, STRT = (P['vIdx'], P['STRT'])
S = [STRT[o:o + l].decode('utf-16-le', 'replace') for o, l in vIdx]
multi = [(k, s) for k, s in enumerate(S) if s.count('\x07\x06') > 1]
print('multi-box strings:', len(multi))
for k, s in multi[:5]:
    print(k, decode_boxes(s))
L = [l for s in S for l in decode_boxes(s)]
print('lines', len(L), 'max', max(map(len, L)))
import statistics
print('mean', round(statistics.mean(map(len, L)), 1))
print('>255:', sum((1 for l in L if len(l) > 255)))
print(sorted((len(l) for l in L))[-10:])
for l in L:
    if len(l) > 300:
        print('LONG', len(l), l[:80])
