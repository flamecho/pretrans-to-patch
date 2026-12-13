"""Hypothesis: the term table stores font-atlas glyph indices (u16) rather than cp932
text.  Search DATA.BIN for the u16 sequences that would spell 藤姫 / 洛北 / 八葉 / 龍神."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_186937f077'))
sys.path.insert(0, _ptp_config.value('input_ea0505bfe1'))
from cdarx import CDAR
import emit_v7 as E
ch2gi = {v: k for k, v in E.GP.items()}
TERMS = ['藤姫', '洛北', '東寺', '八葉', '龍神', '安倍晴明', '内裏', '羅城門跡', '陰陽師']
print('gi lookup:', {t: [ch2gi.get(c) for c in t] for t in TERMS})
ins = []
for t in TERMS:
    gis = [ch2gi.get(c) for c in t]
    if None in gis:
        continue
    ins.append((t, b''.join((struct.pack('<H', g) for g in gis)), b''.join((struct.pack('>H', g) for g in gis))))
c = CDAR(_ptp_config.value('input_134c52928b'))
for t, le, be in ins:
    hits = []
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        if le in d:
            hits.append((i, 'LE', d.find(le)))
        if be in d:
            hits.append((i, 'BE', d.find(be)))
    print('%-8s LE=%s BE=%s -> %s' % (t, le.hex(), be.hex(), hits[:8]))
