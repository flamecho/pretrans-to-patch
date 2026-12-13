raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, re
sys.path.insert(0, _ptp_config.value('input_a5734bfb93'))
from malie_extract import parse_exec, decode_boxes
P = parse_exec(open('dump/mem.bin', 'rb').read()[4926552:])
FUNCS, VD, VC, vIdx, STRT = (P['FUNCS'], P['VM_DATA'], P['VM_CODE'], P['vIdx'], P['STRT'])
print('funcs', len(FUNCS))
names = [n for n, i, c in FUNCS]
for kw in ['dict', 'term', 'word', 'gloss', 'kan', 'ziten', 'jiten', 'hyou', 'hyo', 'tip']:
    hit = [n for n in names if kw in n.lower()]
    if hit:
        print(kw, hit[:10])
print('--- sample funcs ---')
print(names[:40])
print('--- funcs with 用語 like ---')
print([n for n in names if '用語' in n or '辞典' in n][:10])
