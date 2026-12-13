"""Resolve legacy UGUI default-font references through this title's externals."""
from pathlib import Path
import hashlib, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT
from font_preview import aligned_string

def apply_legacy_fonts(envs):
    edits = []
    for filename in ('level1', 'sharedassets1.assets'):
        env = envs[filename]
        refs = [i + 1 for i, ref in enumerate(env.file.externals) if ref.name == 'resources.assets']
        assert len(refs) == 1
        resource_id = refs[0]
        for o in env.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            head = o.parse_monobehaviour_head()
            if not head.m_Script:
                continue
            cls = head.m_Script.deref_parse_as_object().m_ClassName
            if cls != 'Text':
                continue
            old = bytes(o.data) if o.data is not None else o.get_raw_data()
            text, end = aligned_string(old, 144)
            assert end == len(old), (filename, o.path_id, end, len(old))
            before = struct.unpack_from('<iq', old, 88)
            if before[0]:
                assert env.file.externals[before[0] - 1].name == 'unity default resources'
                assert before[1] == 10102
            else:
                assert before == (0, 0)
            new = bytearray(old)
            struct.pack_into('<iq', new, 88, resource_id, 61)
            assert old[:88] == new[:88] and old[100:] == new[100:]
            o.set_raw_data(bytes(new))
            edits.append(dict(file=filename, pid=o.path_id, component=cls, object=head.m_GameObject.deref_parse_as_object().m_Name, text=text, font_before=list(before), font_after=[resource_id, 61], font_family='WenKai Regular native dynamic TTF', size=struct.unpack_from('<I', old, 100)[0], best_fit=bool(struct.unpack_from('<I', old, 108)[0]), original_size_style_and_geometry_unchanged=True, source_sha256=hashlib.sha256(old).hexdigest(), candidate_sha256=hashlib.sha256(new).hexdigest()))
    return edits

def audit_default_tmp(env):
    settings = next((o for o in env.objects if o.path_id == 77))
    head = settings.parse_monobehaviour_head()
    assert head.m_Script.deref_parse_as_object().m_ClassName == 'TMP_Settings'
    raw = settings.get_raw_data()
    assert struct.unpack_from('<iq', raw, 100) == (0, 75)
    return dict(file='resources.assets', pid=77, default_font_offset=100, default_font=[0, 75], candidate_family='WenKai Regular', source_unchanged=True, note='Null TextMeshProUGUI font assets resolve through TMP_Settings defaultFontAsset 75')
if __name__ == '__main__':
    import UnityPy
    envs = {name: UnityPy.load(str(ROOT / 'romfs_v102/Data' / name)) for name in ('level1', 'sharedassets1.assets', 'resources.assets')}
    out = dict(legacy_changes=apply_legacy_fonts(envs), tmp_default=audit_default_tmp(envs['resources.assets']))
    (ROOT / 'font_layout/component_font_evidence.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('legacy', len(out['legacy_changes']), 'TMP default', out['tmp_default'])
