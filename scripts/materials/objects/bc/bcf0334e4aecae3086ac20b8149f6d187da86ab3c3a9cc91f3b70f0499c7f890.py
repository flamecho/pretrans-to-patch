raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
import sys, json, zipfile, importlib.util, hashlib
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_6511c2a794'))
sys.path.insert(0, _ptp_config.value('input_2b410ec98d'))
from UnityPy import load
sys.path.insert(0, _ptp_config.value('input_0323d83768'))
from title_psarc import Psarc
root = Path(_ptp_config.value('input_a5cc7032aa'))
work = Path(_ptp_config.value('input_c634a6bec5'))
pairs = [('MAIN', 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.4_Alpha8原版8MiB_A阴影_待实机复测_20261207.zip', Path(_ptp_config.value('input_abd6a83526'))), ('FAN', 'TOKYO_YAMANOTE_BOYS_FAN_PSV_v0.2.1_Alpha8原版8MiB_A阴影_待实机复测_20261207.zip', Path(_ptp_config.value('input_feed117fb0')))]
for label, zname, origp in pairs:
    z = zipfile.ZipFile(root / zname)
    pth = next((n for n in z.namelist() if n.endswith('/archive.psarc')))
    patched = z.read(pth)
    tmp = work / f'{label}_archive.psarc'
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_bytes(patched)
    o, p = (Psarc(origp), Psarc(tmp))
    ofile = work / f'{label}_orig_resources.assets'
    pfile = work / f'{label}_patch_resources.assets'
    ofile.write_bytes(o.read('Media/resources.assets'))
    pfile.write_bytes(p.read('Media/resources.assets'))
    oe, pe = (load(str(ofile)), load(str(pfile)))
    om = {x.path_id: x for x in oe.objects}
    pm = {x.path_id: x for x in pe.objects}
    dif = [pid for pid in sorted(set(om) & set(pm)) if om[pid].get_raw_data() != pm[pid].get_raw_data()]
    print('\n', label, 'objects', len(om), len(pm), 'changed', dif)
    for pid in dif:
        a, b = (om[pid], pm[pid])
        print('OBJ', pid, 'type', a.type.name, 'orig_size', len(a.get_raw_data()), 'patch_size', len(b.get_raw_data()), 'orig_sha', hashlib.sha256(a.get_raw_data()).hexdigest(), 'patch_sha', hashlib.sha256(b.get_raw_data()).hexdigest())
        if a.type.name == 'TextAsset':
            ta = a.read_typetree()
            tb = b.read_typetree()
            for key in ta:
                if ta[key] != tb.get(key):
                    av = ta[key]
                    bv = tb.get(key)
                    print(' FIELD', key, 'orig', repr(av)[:800], 'patch', repr(bv)[:800])
        if a.type.name == 'Font':
            ta = a.read_typetree()
            tb = b.read_typetree()
            print(' font', ta.get('m_Name'), len(ta.get('m_CharacterRects', [])), len(tb.get('m_CharacterRects', [])))
            old = {x['index']: x for x in ta.get('m_CharacterRects', [])}
            new = {x['index']: x for x in tb.get('m_CharacterRects', [])}
            print(' glyph_ids', len(old), len(new), 'added', len(set(new) - set(old)), 'removed', len(set(old) - set(new)))
            print(' nonmap fields equal', {k: v for k, v in ta.items() if k != 'm_CharacterRects'} == {k: v for k, v in tb.items() if k != 'm_CharacterRects'})
