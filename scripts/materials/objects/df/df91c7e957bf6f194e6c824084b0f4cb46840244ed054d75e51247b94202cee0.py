raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy, json
p = _ptp_config.value('input_edb29087ee')
e = UnityPy.load(p)
for o in e.objects:
    if o.type.name == 'MonoBehaviour' and (o.peek_name() or '').startswith('FOT-TsukuBMin'):
        t = o.read_typetree()
        print(json.dumps(t['m_CharacterTable'][0], ensure_ascii=True)[:1600])
        break
