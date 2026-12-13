raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os
sys.path.insert(0, _ptp_config.value('input_9611bc5597'))
import UnityPy
want = set(sys.argv[1:])
env = UnityPy.load('psarc_out/Media/resources.assets')
os.makedirs('ta2', exist_ok=True)
for obj in env.objects:
    if obj.type.name != 'TextAsset':
        continue
    d = obj.read()
    nm = getattr(d, 'm_Name', None) or getattr(d, 'name', '')
    raw = d.m_Script
    if isinstance(raw, str):
        raw = raw.encode('utf-8', 'surrogateescape')
    if nm in want:
        fn = 'ta2/%s_pid%d.bin' % (nm, obj.path_id)
        open(fn, 'wb').write(raw)
        print('wrote', fn, len(raw))
