raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_f971a3544f'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_6469fa8894'), 'rb').read()
for word in ['見なかったことにしよう', '通れないんじゃ仕方ない']:
    k = word.encode('cp932')
    i = d.find(k)
    lo = max(0, i - 60)
    hi = i + 20
    print(f'{word}: {d[lo:hi].hex()}')
    print(' dec:', decode_text(d[lo:hi]))
