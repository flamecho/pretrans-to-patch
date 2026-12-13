raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, json
sys.path.insert(0, _ptp_config.value('input_8ca4db676d'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_77e893da0a'), 'rb').read()
parts = d.split(b'\x00')
npairs = len(parts) // 2
varmap = {}
for pid in range(npairs):
    kanji = parts[2 * pid]
    kana = parts[2 * pid + 1] if 2 * pid + 1 < len(parts) else b''
    if kanji or kana:
        varmap[pid] = {'kanji': decode_text(kanji), 'kana': decode_text(kana)}
print('pairs:', npairs, 'non-empty:', len(varmap))
json.dump({str(k): v for k, v in varmap.items()}, open(_ptp_config.value('input_05375080e1'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
for pid in [46, 47, 48, 25, 35, 53, 54, 122, 30, 244, 245, 259, 379, 473, 475, 479, 480, 528, 1268, 1065, 1122, 1594, 1083, 1485]:
    e = varmap.get(pid)
    print(f'id {pid:#05x} ({pid:4d}) -> {e}')
