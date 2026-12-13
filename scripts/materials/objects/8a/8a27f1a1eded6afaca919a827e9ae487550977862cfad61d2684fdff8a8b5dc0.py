"""Resolve prefab consumers and review serialized visible text without rewriting."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
import json
import re
import struct
from continue_intake import W, ROOT, save, PATCH, PREFIX, progress
import UnityPy
import zipfile

def main():
    details = []
    raw_unknown = []
    ui = []
    fonts = []
    members = sorted((p for p in (ROOT / 'Data/StreamingAssets/prefab').iterdir() if p.suffix == '.jp' or p.name == 'logo'))
    members += [ROOT / 'Data/level0', ROOT / 'Data/resources.assets', ROOT / 'Data/sharedassets0.assets', ROOT / 'Data/globalgamemanagers.assets']
    with zipfile.ZipFile(PATCH) as z:
        for p in members:
            rel = p.relative_to(ROOT).as_posix()
            env = UnityPy.load(str(p))
            objs = {o.path_id: o for o in env.objects}
            old = UnityPy.load(z.read(PREFIX + rel)) if PREFIX + rel in z.namelist() else env
            oldobjs = {o.path_id: o for o in old.objects}

            def ref(ptr):
                if not isinstance(ptr, dict) or ptr.get('m_FileID') != 0:
                    return None
                obj = objs.get(ptr.get('m_PathID'))
                if obj is None:
                    return None
                try:
                    tree = obj.read_typetree()
                    go = tree.get('m_GameObject', {})
                    parent = objs.get(go.get('m_PathID'))
                    return dict(path_id=obj.path_id, type=obj.type.name, name=tree.get('m_Name'), game_object_name=parent.read_typetree().get('m_Name') if parent else None)
                except Exception:
                    return None
            for o in env.objects:
                if o.type.name not in {'Font', 'MonoBehaviour', 'MonoScript'}:
                    continue
                try:
                    t = o.read_typetree()
                except Exception:
                    raw = o.get_raw_data()
                    strings = []
                    for i in range(0, len(raw) - 4, 4):
                        length = struct.unpack_from('<I', raw, i)[0]
                        if not 1 <= length <= 2000 or i + 4 + length > len(raw):
                            continue
                        try:
                            s = raw[i + 4:i + 4 + length].decode('utf-8')
                        except UnicodeDecodeError:
                            continue
                        if all((c.isprintable() or c in '\n\r\t' for c in s)) and re.search('[A-Za-z\u3040-ヿ一-鿿]', s):
                            strings.append(dict(offset=i, text=s))
                    raw_unknown.append(dict(member=rel, path_id=o.path_id, bytes=len(raw), strings=strings))
                    continue
                if o.type.name == 'Font':
                    fonts.append(dict(member=rel, path_id=o.path_id, name=t.get('m_Name'), font_names=t.get('m_FontNames'), fontdata_bytes=len(t.get('m_FontData', []))))
                if o.type.name == 'MonoBehaviour':
                    go = ref(t.get('m_GameObject'))
                    name = go.get('name') if go else None
                    if 'm_Text' in t:
                        prev = oldobjs[o.path_id].read_typetree()
                        ui.append(dict(member=rel, path_id=o.path_id, game_object=name, source=t['m_Text'], current=prev['m_Text'], font=t.get('m_FontData')))
                    if any((k in t for k in ['MainText', 'mainTextFontSize', 'm_CharacterLimit', 'NameText', 'prologueText'])) or rel.endswith('level0'):
                        references = {k: ref(v) for k, v in t.items() if isinstance(v, dict) and 'm_PathID' in v}
                        details.append(dict(member=rel, path_id=o.path_id, game_object=name, tree=t, references=references))
    save(W / 'prefab_consumer_details.json', details)
    save(W / 'untyped_level0_string_scan.json', raw_unknown)
    save(W / 'ui_baseline_review.json', ui)
    save(W / 'font_binding_review.json', fonts)
    print('Unknown', json.dumps(raw_unknown, ensure_ascii=False))
    for row in details:
        print(row['member'], row['path_id'], row['game_object'], {k: v for k, v in row['tree'].items() if k not in ['m_GameObject', 'm_Script', 'm_EditorClassIdentifier']})
        print('REFS', row['references'])
    print('UI wording unique')
    for (a, b), n in Counter(((r['source'], r['current']) for r in ui if r['source'] and len(r['source']) < 130)).items():
        print(n, repr(a), '=>', repr(b))
    progress(_ptp_config.value('text_data_ff1466cfe2'))
if __name__ == '__main__':
    main()
