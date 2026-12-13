"""Verify native Resources font paths still resolve to the patched font objects."""
from pathlib import Path
import hashlib, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from font_preview import aligned_string
import UnityPy

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    manager = UnityPy.load(str(ROOT / 'romfs_v102/Data/globalgamemanagers'))
    src = UnityPy.load(str(ROOT / 'romfs_v102/Data/resources.assets'))
    dst = UnityPy.load(str(ROOT / 'font_layout/candidate/resources.assets'))
    original = {o.path_id: o for o in src.objects}
    candidate = {o.path_id: o for o in dst.objects}
    rm = next((o for o in manager.objects if o.type.name == 'ResourceManager'))
    tree = rm.read_typetree()
    external = [(i + 1, e.name) for i, e in enumerate(manager.file.externals)]
    resource_external, = [i for i, name in external if name == 'resources.assets']
    expected = 'fonts & materials/blackishhousesidea/zenkakugothicnew-medium sdf'
    matches = [p for name, p in tree['m_Container'] if name == expected]
    assert len(matches) == 3
    typed = []
    for p in matches:
        assert p['m_FileID'] == resource_external
        oid = p['m_PathID']
        old = original[oid]
        new = candidate[oid]
        if old.type.name == 'MonoBehaviour':
            h = old.parse_monobehaviour_head()
            cls = h.m_Script.deref_parse_as_object().m_ClassName
            assert cls == 'TMP_FontAsset' and oid == 70
            old_name, _ = aligned_string(old.get_raw_data(), 28)
            new_name, _ = aligned_string(new.get_raw_data(), 28)
            assert old_name == new_name == 'ZenKakuGothicNew-Medium SDF'
        else:
            cls = old.type.name
        typed.append(dict(path_id=oid, type=cls))
    fallback = original[73]
    h = fallback.parse_monobehaviour_head()
    assert h.m_Script.deref_parse_as_object().m_ClassName == 'FontFallbackSettingsRuntime'
    assert fallback.get_raw_data() == candidate[73].get_raw_data()
    raw = fallback.get_raw_data()
    assert 'Fonts & Materials/BlackishHouseSideA'.encode() in raw
    assert 'ZenKakuGothicNew-Medium SDF'.encode() in raw
    dep = next((x for x in tree['m_DependentAssets'] if x['m_Object'] == dict(m_FileID=resource_external, m_PathID=73)))
    assert dict(m_FileID=resource_external, m_PathID=70) in dep['m_Dependencies']
    allpaths = []
    for name, p in tree['m_Container']:
        if p['m_FileID'] != resource_external or p['m_PathID'] not in (66, 67, 68, 69, 70, 71, 75):
            continue
        oid = p['m_PathID']
        old = original[oid]
        new = candidate[oid]
        old_name, _ = aligned_string(old.get_raw_data(), 28)
        new_name, _ = aligned_string(new.get_raw_data(), 28)
        assert old_name == new_name
        allpaths.append(dict(path=name, font=oid, object_name=old_name, identity_unchanged=True))
    result = dict(status='PASS', runtime_tested=False, resource_manager_file='globalgamemanagers', resource_manager_id=rm.path_id, resource_external_id=resource_external, font70_resource_path=expected, path_entries=typed, exactly_one_tmp_font_match=True, fallback_settings_73_unchanged=True, fallback_settings_dependency=dep, all_font_resource_paths=allpaths, resource_manager_sha256=sha(rm.get_raw_data()), candidate_resources_sha256=sha((ROOT / 'font_layout/candidate/resources.assets').read_bytes()))
    (ROOT / 'font_layout/resource_identity_acceptance.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('PASS resource identity', len(allpaths), 'font paths;', expected, '-> resources.assets PID70')
if __name__ == '__main__':
    main()
