"""Look for a kana -> kanji pairing table: find every place where the kana reading of a
term is followed (within a short window) by its kanji form."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_9b2b32d88a'))
sys.path.insert(0, _ptp_config.value('input_0fd9a922a9'))
from cdarx import CDAR
import emit_v7 as E
c = CDAR(_ptp_config.value('input_541e531ba8'))
PAIRS = [('ふじひめ', '藤姫'), ('りゅうじん', '龍神'), ('はちよう', '八葉'), ('とうじ', '東寺'), ('あべのせいめい', '安倍晴明'), ('らくせい', '洛西'), ('らくとう', '洛東'), ('らくほく', '洛北')]
WIN = 120
for kana, kanji in PAIRS:
    kb = E.TAG if False else None
    INV = {}
    for cc, ch in E.TABLE.items():
        if ch:
            INV.setdefault(ch, bytes([cc]))
    for cc, ch in E.SPECIAL.items():
        INV.setdefault(ch, bytes([cc]))
    kb = b''.join((INV.get(ch) or ch.encode('cp932') for ch in kana))
    jb = kanji.encode('cp932')
    hits = []
    for i in range(c.count):
        try:
            d = c.data(i)
        except Exception:
            continue
        p = 0
        while True:
            a = d.find(kb, p)
            if a < 0:
                break
            b = d.find(jb, a, a + WIN)
            if b >= 0:
                hits.append((i, a, b - a))
            p = a + 1
    print('%-12s(%s) + %-8s  pairs: %s' % (kana, kb.hex(), kanji, hits[:10]))
