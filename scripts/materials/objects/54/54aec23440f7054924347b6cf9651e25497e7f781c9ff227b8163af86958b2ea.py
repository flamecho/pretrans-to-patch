raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import zipfile, json, hashlib
from pathlib import Path
import UnityPy
zpath = Path(_ptp_config.value('input_1fdf7a50b9'))
with zipfile.ZipFile(zpath) as z:
    print('ZIP MEMBERS')
    for i in z.infolist():
        if i.filename.startswith('atmosphere/'):
            print(i.filename, i.file_size, hashlib.sha256(z.read(i.filename)).hexdigest())
    names = [n for n in z.namelist() if n.endswith('/resources.assets')]
    data = z.read(names[0])
    p = Path(_ptp_config.value('input_aa6286e5c8'))
    p.write_bytes(data)
env = UnityPy.load(str(p))
print('OBJECTS', len(env.objects))
for obj in env.objects:
    typ = obj.type.name
    name = obj.peek_name()
    if typ in ('Font', 'TMP_FontAsset', 'TextAsset', 'MonoBehaviour', 'Texture2D', 'Material'):
        if typ != 'MonoBehaviour' or any((s in (name or '').lower() for s in ('font', 'setting', 'option', 'text', 'label', 'ui'))):
            print(typ, obj.path_id, repr(name))
            if typ == 'MonoBehaviour':
                try:
                    tree = obj.read_typetree()
                    print('  SCRIPT', tree.get('m_EditorClassIdentifier'), tree.get('m_Name'))
                    print('  KEYS', list(tree.keys())[:20])
                except Exception as e:
                    print('  ERROR', repr(e))
