raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os
sys.path.insert(0, _ptp_config.value('input_55d0a69b19'))
import UnityPy
env = UnityPy.load('psarc_out/Media/resources.assets')
rows = []
for obj in env.objects:
    if obj.type.name != 'TextAsset':
        continue
    d = obj.read()
    nm = getattr(d, 'm_Name', None) or getattr(d, 'name', '')
    raw = d.m_Script
    if isinstance(raw, str):
        raw = raw.encode('utf-8', 'surrogateescape')
    rows.append((nm, obj.path_id, raw))
rows.sort()
for nm, pid, raw in rows:
    print('%-22s pid=%6d len=%8d head=%r' % (nm, pid, len(raw), raw[:12]))
