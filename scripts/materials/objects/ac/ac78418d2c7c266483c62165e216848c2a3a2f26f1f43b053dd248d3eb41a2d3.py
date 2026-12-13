"""Keep v0.1.2 intact except its single name-entry Lua member."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_55908fe685 as _ptp_config
import copy
import json
import zipfile
from pathlib import Path
from nameentry_unicode_fix import patch_nameentry, repertoires, verify_structure
from native_bea_stream_guard import stream_contracts
from patch_codecs import bea_replace, members, unpack
from project_io import REPORT, WORK, progress, save_json, sha
ROOT = WORK / 'analysis/nameentry_v013'
STAGE = WORK / 'build/nameentry_v013/stage'

def main():
    release = json.loads((WORK / 'analysis/bootfix_v012/release_final.json').read_text(encoding='utf-8'))
    assert sha(Path(release['path']).read_bytes()) == release['sha256']
    audit = copy.deepcopy(json.loads((WORK / 'analysis/bootfix_v012/build_audit.json').read_text(encoding='utf-8')))
    assert not STAGE.exists()
    changed, member_checks, helper_source = ([], 0, None)
    with zipfile.ZipFile(release['path']) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['resources'] == audit['resources']
        for row in audit['resources']:
            data = archive.read(row['path'])
            assert sha(data) == row['sha256']
            target = data
            if row['path'].endswith('/lua.nxonnx32.bea'):
                old = {m[0]: m for m in members(data)}
                source = unpack(data, old['lua/nameentry.lua'])
                patched, helper_source = patch_nameentry(source)
                assert source == (WORK / 'original/effective/members/lua.nxonnx32.bea/lua/nameentry.lua').read_bytes()
                assert verify_structure(source, patched) == 8
                target = bea_replace(data, {'lua/nameentry.lua': patched})
                new = {m[0]: m for m in members(target)}
                for name, original in old.items():
                    if name != 'lua/nameentry.lua':
                        updated = new[name]
                        assert unpack(data, original) == unpack(target, updated)
                        assert data[original[3]:original[3] + original[1]] == target[updated[3]:updated[3] + updated[1]]
                        member_checks += 1
                (ROOT / 'nameentry_fixed.lua').write_bytes(patched)
                (ROOT / 'helper_source.lua').write_text(helper_source, encoding='utf-8')
                changed.append({'path': row['path'], 'before_sha256': sha(data), 'after_sha256': sha(target), 'member': 'lua/nameentry.lua', 'source_member_sha256': sha(source), 'target_member_sha256': sha(patched), 'other_lua_members_encoded_unchanged': member_checks})
            assert not stream_contracts(target)['issues']
            destination = STAGE / row['path']
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as handle:
                handle.write(target)
            row.update(sha256=sha(target), bytes=len(target))
    assert len(changed) == 1 and member_checks == 32
    supported, added = repertoires()
    scope = {'version': '0.1.3', 'baseline_version': '0.1.2', 'baseline_sha256': release['sha256'], 'changed_resources': changed, 'unchanged_resources': 31, 'new_name_supported_han': len(added), 'supported_repertoire_sha256': sha(supported.encode('utf-8')), 'added_han_repertoire_sha256': sha(added.encode('utf-8')), 'font_unchanged': True, 'wording_wrap_voice_and_branches_unchanged': True, 'native_checks_retained_for_existing_characters_and_other_languages': True, 'unsupported_font_glyphs_not_unconditionally_accepted': True, 'cancel_empty_role_name_and_confirmation_branches_preserved': True, 'runtime_tested': False}
    audit.update(version='0.1.3', nameentry_repair=scope)
    save_json(ROOT / 'build_audit.json', audit)
    save_json(ROOT / 'exact_scope.json', scope)
    save_json(REPORT / '姓名输入修订_v0.1.3范围.json', scope)
    progress(_ptp_config.value('text_data_f298c5a733'))
    print(json.dumps(scope, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
