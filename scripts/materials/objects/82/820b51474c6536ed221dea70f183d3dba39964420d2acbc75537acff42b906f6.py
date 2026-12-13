"""Native UI inventory: selectors are exact VAs in the source-locked PE."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import json, struct
from inspect_native import pe, base, SOURCE, ROOT
from prepare_text import chapter, normal, dump
from supplements import SYSTEM
ENGINE = _ptp_config.value('engine_013273326b')
WINDOWS = _ptp_config.value('windows_3875e5f0b4')
for k, v in SYSTEM.items():
    if any((q in k for q in ('でき', '情報', '正しく', 'ファイル', 'データ', '実行', 'ディスク', 'ラベル', 'オブジェクト', 'DVD', 'ＤＶＤ', '読め', '更新'))):
        WINDOWS.setdefault(k, v)
WINDOWS.update(_ptp_config.value('text_mapping_fa00ab3d03'))

def cstring(address):
    p = pe.get_offset_from_rva(address - base)
    e = pe.__data__.find(b'\x00', p)
    return pe.__data__[p:e].decode('cp932')

def main():
    ledger = []
    for address, (s, t) in ENGINE.items():
        assert cstring(address) == s, (hex(address), cstring(address), s)
        ledger.append(dict(va=address, offset=pe.get_offset_from_rva(address - base), source=s, translation=t, kind='engine', provenance='direct-model:native-ui'))
    b = bytes(pe.__data__)
    lo = pe.get_offset_from_rva(4481024 - base)
    hi = pe.get_offset_from_rva(4493312 - base)
    sbytes = '～'.encode('cp932')
    pos = lo
    while (pos := b.find(sbytes, pos, hi)) >= 0:
        e = b.index(0, pos)
        try:
            s = b[pos:e].decode('cp932')
            t = chapter(s)
        except (UnicodeError, KeyError):
            t = None
        if t is not None:
            ledger.append(dict(va=base + pe.get_rva_from_offset(pos), offset=pos, source=s, translation=t, kind='chapter-fallback', provenance='direct-model:chapter'))
            pos = e
        else:
            pos += 2
    names = json.loads((ROOT / 'namesdat-strings.json').read_text('utf-8'))
    for r in names:
        s = r.get('source', r.get('text'))
        t = chapter(s)
        assert t
        ledger.append(dict(file='AdvData/DAT/names.dat', offset=r['offset'], source=s, translation=t, kind='chapter-record', provenance='direct-model:chapter'))
    dump('native-translation-ledger.json', ledger)
    dump('windows-ui-translations.json', [dict(source=s, translation=t, provenance='direct-model:windows-ui') for s, t in WINDOWS.items()])
    print('NATIVE', len(ledger), 'CHAPTER_FALLBACK', sum((r['kind'] == 'chapter-fallback' for r in ledger)), 'WINDOWS', len(WINDOWS))
if __name__ == '__main__':
    main()
