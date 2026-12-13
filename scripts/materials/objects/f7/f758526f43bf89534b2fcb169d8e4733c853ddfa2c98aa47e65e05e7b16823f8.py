raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os, json
sys.path.insert(0, _ptp_config.value('input_13ef0a86a2'))
import UnityPy
env = UnityPy.load('psarc_out/Media/resources.assets')
out = 'ta_out'
os.makedirs(out, exist_ok=True)
mans = []
for obj in env.objects:
    if obj.type.name != 'TextAsset':
        continue
    d = obj.read()
    name = getattr(d, 'm_Name', None) or getattr(d, 'name', '')
    try:
        raw = d.m_Script
    except Exception:
        raw = d.script if hasattr(d, 'script') else b''
    if isinstance(raw, str):
        raw = raw.encode('utf-8', 'surrogateescape')
    mans.append((name, len(raw)))
    with open(os.path.join(out, name + '.lua'), 'wb') as f:
        f.write(raw)
mans.sort()
for n, l in mans:
    print(f'{n}\t{l}')
