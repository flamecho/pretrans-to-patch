raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import UnityPy, struct, collections
env = UnityPy.load(_ptp_config.value('input_054650581c'))
mb = [o for o in env.objects if o.type.name == 'MonoBehaviour']
print('MB count', len(mb))
o = mb[0]
d = o.read()
print('read type', type(d))
print('attrs', [a for a in dir(d) if not a.startswith('__')][:40])
try:
    print('m_Script', d.m_Script, type(d.m_Script))
except Exception as e:
    print('m_Script err', e)
raw = o.get_raw_data()
print('raw len', len(raw), 'head', raw[:48].hex())
ms = [x for x in env.objects if x.type.name == 'MonoScript']
print('monoscript count', len(ms))
if ms:
    d2 = ms[0].read()
    print('ms attrs', [a for a in dir(d2) if not a.startswith('_')][:30])
    print('class', getattr(d2, 'm_ClassName', None), 'ns', getattr(d2, 'm_Namespace', None))
