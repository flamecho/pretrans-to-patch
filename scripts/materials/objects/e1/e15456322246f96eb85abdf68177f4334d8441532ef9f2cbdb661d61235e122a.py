raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
import UnityPy
from collections import Counter
import struct
import zipfile
from fontTools.ttLib import TTFont
import io
intake = json.loads((WORK / 'intake.json').read_text(encoding='utf-8'))
with zipfile.ZipFile(intake['baseline']) as z:
    key, = [n for n in z.namelist() if n.endswith('/prefab/advui.jp')]
    env = UnityPy.load(z.read(key))
    for obj in env.objects:
        if obj.type.name == 'Font':
            tree = obj.read_typetree()
            font = TTFont(io.BytesIO(bytes(tree['m_FontData'])))
            cmap = font.getBestCmap()
            print('FONT', tree['m_Name'], font['head'].unitsPerEm, [(chr(cp), font['hmtx'][cmap[cp]][0] * 32 / font['head'].unitsPerEm) for cp in (38463, 12300, 12301, ord('A'))])
            (WORK / 'baseline_font.ttf').write_bytes(bytes(tree['m_FontData']))
            break
    main = next((o.read_typetree() for o in env.objects if o.type.name == 'MonoBehaviour' and o.path_id == -8759402946995661488))
    print('BODY_FONT', main['m_FontData'])
for name in ('prologue', 'charasel', 'advui'):
    env = UnityPy.load(str(WORK / f'unpacked/romfs/Data/StreamingAssets/prefab/{name}.jp'))
    for obj in env.objects:
        if obj.type.name == 'MonoBehaviour':
            tree = obj.read_typetree()
            if 'm_CharacterLimit' in tree:
                print('INPUT', name, obj.path_id, tree['m_CharacterLimit'], tree.get('m_Validation'), list(tree))
data = (WORK / 'unpacked/romfs/Data/Managed/Metadata/global-metadata.dat').read_bytes()
_, _, table, size, pool, extent = struct.unpack_from('<6I', data)
texts = [data[pool + off:pool + off + n].decode('utf8') for n, off in struct.iter_unpack('<II', data[table:table + size])]
save(WORK / 'all_metadata_literals.json', texts)
print('EARLY', list(enumerate(texts[:145])))
print('NATIVE_UI', [(i, t) for i, t in enumerate(texts) if 1938 <= i < 1960 or 3588 <= i <= 3640 or 4048 <= i <= 4103])
