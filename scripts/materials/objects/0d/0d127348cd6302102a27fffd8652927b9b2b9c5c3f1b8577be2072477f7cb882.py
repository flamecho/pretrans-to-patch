raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os
sys.path.insert(0, _ptp_config.value('input_08392d45e3'))
import UnityPy
p = sys.argv[1]
env = UnityPy.load(p)
print('files:', list(env.files.keys()))
cnt = {}
for obj in env.objects:
    cnt[obj.type.name] = cnt.get(obj.type.name, 0) + 1
print(cnt)
