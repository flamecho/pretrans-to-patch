"""Find every CDAR entry containing a kanji form of a glossary term, and show the
surrounding bytes so we can tell whether it is an ordered name table."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_85d7a6f9b2'))
sys.path.insert(0, _ptp_config.value('input_caa1abb3ea'))
from cdarx import CDAR
import emit_v7 as E
c = CDAR(_ptp_config.value('input_787f9a6aee'))
TERMS = ['藤姫', '東寺', '八葉', '龍神', '安倍晴明', '怨霊', '荘園', '殿上人', '内裏', '洛北', '洛西']
print('entries:', c.count)
for t in TERMS:
    tb = t.encode('cp932')
    hits = []
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        if tb in d:
            hits.append(i)
    print('%-8s enc=%s -> %s' % (t, tb.hex(), hits[:12]))
