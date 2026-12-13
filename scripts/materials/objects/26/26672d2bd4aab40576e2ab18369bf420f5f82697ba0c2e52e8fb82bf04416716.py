raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy
p = _ptp_config.value('input_ac1afee66d')
e = UnityPy.load(p)
for o in e.objects:
    if o.type.name == 'TextAsset':
        n = o.peek_name() or ''
        if 'FontInfo' in n:
            print(o.path_id, n)
            try:
                print('read', repr(o.read()))
            except Exception as ex:
                print('read error', repr(str(ex)))
            try:
                print('tree', repr(o.read_typetree())[:1000])
            except Exception as ex:
                print('tree error', repr(str(ex)))
