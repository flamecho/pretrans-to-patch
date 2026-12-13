raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy
p = _ptp_config.value('input_6b4d351ad5')
env = UnityPy.load(p)
for o in env.objects:
    try:
        n = o.peek_name() or ''
    except:
        n = ''
    if o.type.name in ('MonoBehaviour', 'Font') and any((s.lower() in n.lower() for s in ('tsuku', 'chiaro', 'liberation', 'font'))):
        print('OBJ', o.path_id, o.type.name, repr(n))
        for meth in ('read', 'read_typetree'):
            try:
                v = getattr(o, meth)()
                print(meth, type(v), repr(v)[:1000])
            except Exception as e:
                print(meth, 'ERR', type(e).__name__, repr(str(e)))
