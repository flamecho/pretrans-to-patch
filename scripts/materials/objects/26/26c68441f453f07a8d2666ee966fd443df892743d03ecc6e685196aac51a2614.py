"""Build the kana -> kanji table for the 146 term-variables, then VERIFY each kanji
string against the game's own data (script entry 2087 and DATA.BIN as a whole).

Only terms whose kanji form actually occurs in the game data are considered verified.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_0cb9e2bfd2'))
sys.path.insert(0, _ptp_config.value('input_ec783fa96b'))
from cdarx import CDAR
import emit_v7 as E
KANJI = _ptp_config.value('kanji_b2e8bb5593')
INV = {}
for _c, _ch in E.TABLE.items():
    if _ch:
        INV.setdefault(_ch, bytes([_c]))
for _c, _ch in E.SPECIAL.items():
    INV.setdefault(_ch, bytes([_c]))

def enc(s):
    out = b''
    for ch in s:
        out += INV.get(ch) or ch.encode('cp932')
    return out
c = CDAR(_ptp_config.value('input_168708c9ca'))
script = c.data(2087)
full = open(_ptp_config.value('input_168708c9ca'), 'rb').read()
ver = []
notver = []
for k in sorted(KANJI):
    kanji = KANJI[k]
    kb = enc(kanji)
    in_script = kb in script
    in_data = kb in full
    (ver if in_data else notver).append((k, kanji, in_script, in_data))
print('total mapped:', len(KANJI))
print('verified (kanji present in DATA.BIN):', len(ver))
print('NOT verified:', len(notver))
print()
print('--- not verified ---')
for k, kanji, a, b in notver:
    print('  0x%02X %-10s (VT=%s)' % (k, kanji, E.VT[k]))
