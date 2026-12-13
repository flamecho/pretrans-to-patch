"""Apply native Regular WenKai font to sideA's fourteen legacy UGUI Text objects."""
from pathlib import Path
import hashlib, json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'font_layout')]
from source_inventory import ROOT
from inventory import string

def apply_legacy_fonts(envs):
    edits = []
    for filename in ('level1', 'sharedassets1.assets'):
        env = envs[filename]
        external, = [i + 1 for i, x in enumerate(env.file.externals) if x.name == 'resources.assets']
        for obj in env.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            head = obj.parse_monobehaviour_head()
            if not head.m_Script or head.m_Script.deref_parse_as_object().m_ClassName != 'Text':
                continue
            old = bytes(obj.data) if obj.data is not None else obj.get_raw_data()
            text, end = string(old, 144)
            assert end == len(old)
            font = struct.unpack_from('<iq', old, 88)
            if font[0]:
                assert env.file.externals[font[0] - 1].name == 'unity default resources' and font[1] == 10102
            else:
                assert font == (0, 0)
            new = bytearray(old)
            struct.pack_into('<iq', new, 88, external, 58)
            assert new[:88] == old[:88] and new[100:] == old[100:]
            obj.set_raw_data(bytes(new))
            edits.append(dict(file=filename, pid=obj.path_id, text=text, font_before=font, font_after=[external, 58], size=struct.unpack_from('<I', old, 100)[0], style=struct.unpack_from('<I', old, 104)[0], source_sha256=hashlib.sha256(old).hexdigest(), candidate_sha256=hashlib.sha256(new).hexdigest(), original_size_style_geometry_unchanged=True))
    assert len(edits) == 14, len(edits)
    return edits

def audit_default_tmp(env):
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        head = obj.parse_monobehaviour_head()
        if not head.m_Script or head.m_Script.deref_parse_as_object().m_ClassName != 'TMP_Settings':
            continue
        raw = obj.get_raw_data()
        name, p = string(raw, 28)
        default = struct.unpack_from('<iq', raw, p + 36)
        assert default == (0, 72), (obj.path_id, p, default)
        return dict(file='resources.assets', pid=obj.path_id, default_font=default, offset=p + 36, unchanged=True, candidate_weight='Regular')
    raise AssertionError('Missing TMP_Settings')
if __name__ == '__main__':
    import UnityPy
    envs = {fn: UnityPy.load(str(ROOT / 'romfs_v101/Data' / fn)) for fn in ('level1', 'sharedassets1.assets', 'resources.assets')}
    result = dict(legacy_changes=apply_legacy_fonts(envs), tmp_default=audit_default_tmp(envs['resources.assets']))
    (ROOT / 'font_layout/component_font_evidence.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('legacy', len(result['legacy_changes']), 'TMP default', result['tmp_default'])
