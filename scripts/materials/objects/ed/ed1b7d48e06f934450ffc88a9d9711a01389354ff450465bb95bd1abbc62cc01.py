raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, json
sys.path.insert(0, _ptp_config.value('input_ec9b0d1756'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_60081156d1'), 'rb').read()
parts = d.split(b'\x00')
n = len(parts) // 4
varmap = {}
for pid in range(n):
    name = parts[4 * pid]
    kana = parts[4 * pid + 2]
    if name or kana:
        varmap[pid] = {'kanji': decode_text(name), 'kana': decode_text(kana)}
print('entries:', n)
json.dump({str(k): v for k, v in varmap.items()}, open(_ptp_config.value('input_69b3f9822d'), 'w', encoding='utf-8'), ensure_ascii=False)
for pid in [46, 47, 48, 25, 35, 53, 54, 122, 30, 244, 245, 259, 379, 473, 479, 480, 528, 1268, 1065, 1122, 1594, 1083, 1485, 475]:
    e = varmap.get(pid)
    print(f"id {pid:#05x} ({pid:4d}) -> {e['kanji']!r} / {e['kana']!r}" if e else f'id {pid:#05x} -> (none)')
