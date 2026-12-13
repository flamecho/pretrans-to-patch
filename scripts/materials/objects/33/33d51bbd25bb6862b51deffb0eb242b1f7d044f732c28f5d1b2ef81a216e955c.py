"""Search DATA.BIN entries for names / kanji forms using the game's mixed encoding."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_fa75560d2f'))
sys.path.insert(0, _ptp_config.value('input_2fcbe558d4'))
from cdarx import CDAR
import emit_final as E
INV = {}
for c_, ch in E.TABLE.items():
    if ch:
        INV.setdefault(ch, bytes([c_]))
for c_, ch in E.SPECIAL.items():
    INV.setdefault(ch, bytes([c_]))
INV.setdefault('、', b'\x06')

def enc(s):
    out = b''
    for ch in s:
        out += INV.get(ch) or ch.encode('cp932')
    return out
c = CDAR(_ptp_config.value('input_e94716d1e6'))
tests = ['元宮', 'あかね', '源頼久', '森村天真', 'イノリ', '流山詩紋', '藤原鷹通', '橘友雅', '永泉', '安倍泰明', '藤姫', 'アクラム', 'イクティダール', 'セフル', '殿上人', '八葉', 'ほっしんのう', '法親王', 'ふどうみょうおう', '不動明王', '文殿', '森村', '流山']
PAT = [(t, enc(t)) for t in tests]
hits = {t: [] for t in tests}
for i in range(c.count):
    try:
        d = c.data(i)
    except Exception:
        continue
    if len(d) < 8:
        continue
    for t, p in PAT:
        if p in d:
            hits[t].append((i, d.count(p)))
    if i % 400 == 0:
        print('...scanned', i, file=sys.stderr)
print('%-14s %-24s %s' % ('term', 'bytes', 'entries(entry:count)'))
for t, p in PAT:
    print('%-14s %-24s %s' % (t, p.hex(), hits[t][:8]))
