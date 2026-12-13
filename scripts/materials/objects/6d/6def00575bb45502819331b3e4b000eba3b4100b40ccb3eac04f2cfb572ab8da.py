"""Build the kana -> kanji table for the 146 term-variables and keep ONLY the entries
whose kanji form actually occurs in the game's own text (searched with the game's mixed
encoding).  Terms the game only ever writes in kana (こころのかけら, のうぜんかずら,
殿上人 ...) are deliberately left as kana.

Outputs tmp15/vtk.py  ->  VTK = {index: display}
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_dccdfa24b1'))
sys.path.insert(0, _ptp_config.value('input_bc621c439c'))
from cdarx import CDAR
import emit_v7 as E
KANJI = _ptp_config.value('kanji_050bc07da9')
INV = {}
for _c, _ch in E.TABLE.items():
    if _ch:
        INV.setdefault(_ch, bytes([_c]))
for _c, _ch in E.SPECIAL.items():
    INV.setdefault(_ch, bytes([_c]))

def enc(s):
    return b''.join((INV.get(ch) or ch.encode('cp932') for ch in s))
full = open(_ptp_config.value('input_239ecfed96'), 'rb').read()
vtk = {}
left = []
for k in sorted(KANJI):
    kb = enc(KANJI[k])
    if kb in full:
        vtk[k] = KANJI[k]
    else:
        left.append((k, KANJI[k], E.VT[k]))
with open(_ptp_config.value('input_950b8175b3'), 'w', encoding='utf-8') as f:
    f.write('# -*- coding: utf-8 -*-\n')
    f.write('"""7e-variable display table: index -> kanji.\n\n')
    f.write('Only entries whose kanji form is actually present in the game data are listed;\n')
    f.write('the rest keep the kana reading (the game writes those in kana itself).\n"""\n')
    f.write('VTK = {\n')
    for k in sorted(vtk):
        f.write('    0x%02X: %r,\n' % (k, vtk[k]))
    f.write('}\n')
print('override entries:', len(vtk))
print('kept as kana:', len(left))
for k, kanji, kana in left:
    print('  0x%02X  %-10s -> keep %s' % (k, kanji, kana))
print('written tmp15/vtk.py')
