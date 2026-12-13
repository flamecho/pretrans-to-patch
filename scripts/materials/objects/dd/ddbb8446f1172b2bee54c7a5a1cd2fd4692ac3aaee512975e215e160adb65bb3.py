raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, json, struct, hashlib
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_a87ea8fa28'))
sys.path.insert(0, str(w / 'pythonpkgs'))
import UnityPy
for name in ['system', 'version']:
    p = w / 'windows_packages' / 'package6' / name
    e = UnityPy.load(str(p))
    print('\nBUNDLE', name, 'objects', [(o.type.name, o.path_id) for o in e.objects])
    for o in e.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        bb = o.get_raw_data()
        nl = struct.unpack_from('<I', bb)[0]
        off = 4 + nl + 3 & ~3
        z = struct.unpack_from('<I', bb, off)[0]
        raw = bb[off + 4:off + 4 + z]
        assert len(raw) == z
        (w / (name + '_raw_textasset.bin')).write_bytes(raw)
        print('TextAsset', d.m_Name, 'bytes', z, 'rawhead', repr(raw[:600]))
        try:
            js = json.loads(raw.decode('utf-8'))
            print('json', type(js).__name__, 'keys', list(js)[:30])
            if isinstance(js, dict):
                print('KEYSHAPES', [(k, type(v).__name__, len(v) if isinstance(v, (str, list, dict)) else str(v)) for k, v in js.items()][:80])
                print('json-sample', json.dumps(js, ensure_ascii=False)[:3000])
        except Exception as x:
            print('non_json_or_decode', repr(x))
