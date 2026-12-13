raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
p = _ptp_config.value('input_9b446d90e1')
print('exists:', os.path.exists(p))
if os.path.exists(p):
    d = open(p, 'rb').read()
    print('size', len(d))
    k = '聞こえない'.encode('cp932')
    i = d.find(k)
    print('聞こえない @', hex(i) if i >= 0 else 'NOT FOUND')
    k2 = '戦わなきゃ'.encode('cp932')
    j = d.find(k2)
    print('戦わなきゃ @', hex(j) if j >= 0 else 'NOT FOUND')
