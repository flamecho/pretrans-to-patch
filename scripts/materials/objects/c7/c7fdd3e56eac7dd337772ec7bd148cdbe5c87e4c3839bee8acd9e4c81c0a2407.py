"""Replace v0.1.3's incomplete name policy; keep all other payloads frozen."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import copy
import json
import zipfile
from pathlib import Path
from nameentry_font_policy_v014 import patch_nameentry, verify_structure
from nameentry_unicode_fix import repertoires
from native_bea_stream_guard import stream_contracts
from patch_codecs import bea_replace, members, unpack
from project_io import REPORT, WORK, progress, save_json, sha
ROOT = WORK / 'analysis/nameentry_v014'
STAGE = WORK / 'build/nameentry_v014/stage'

def main():
    release = json.loads((WORK / 'analysis/nameentry_v013/release_final.json').read_text(encoding='utf-8'))
    assert sha(Path(release['path']).read_bytes()) == release['sha256']
    audit = copy.deepcopy(json.loads((WORK / 'analysis/nameentry_v013/build_audit.json').read_text(encoding='utf-8')))
    assert not STAGE.exists()
    original = (WORK / 'original/effective/members/lua.nxonnx32.bea/lua/nameentry.lua').read_bytes()
    changed, preserved = ([], 0)
    with zipfile.ZipFile(release['path']) as archive:
        assert archive.testzip() is None
        for row in audit['resources']:
            data = archive.read(row['path'])
            assert sha(data) == row['sha256']
            target = data
            if row['path'].endswith('/lua.nxonnx32.bea'):
                before = {m[0]: m for m in members(data)}
                patched, helper_source = patch_nameentry(original)
                assert verify_structure(original, patched) == 8
                target = bea_replace(data, {'lua/nameentry.lua': patched})
                after = {m[0]: m for m in members(target)}
                for name, old in before.items():
                    if name == 'lua/nameentry.lua':
                        continue
                    new = after[name]
                    assert unpack(data, old) == unpack(target, new)
                    assert data[old[3]:old[3] + old[1]] == target[new[3]:new[3] + new[1]]
                    preserved += 1
                (ROOT / 'nameentry_fixed.lua').write_bytes(patched)
                (ROOT / 'helper_source.lua').write_text(helper_source, encoding='utf-8')
                changed.append({'path': row['path'], 'before_sha256': sha(data), 'after_sha256': sha(target), 'member': 'lua/nameentry.lua', 'target_member_sha256': sha(patched), 'other_lua_members_compressed_and_decoded_equal': preserved})
            assert not stream_contracts(target)['issues']
            path = STAGE / row['path']
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(target)
            row.update(sha256=sha(target), bytes=len(target))
    assert len(changed) == 1 and preserved == 32
    supported, _ = repertoires()
    scope = {'version': '0.1.4', 'baseline_version': '0.1.3', 'baseline_sha256': release['sha256'], 'changed_resources': changed, 'unchanged_resource_files': 31, 'japanese_slot_name_policy': 'font-covered printable UTF8, excludes # and blank-only names', 'supported_repertoire_sha256': sha(supported.encode('utf-8')), 'halfwidth_ascii_letters_and_digits_supported': True, 'original_english_slot_policy_preserved': True, 'font_wording_wrap_voice_and_other_branches_unchanged': True, 'cancel_empty_role_name_confirmation_and_save_flow_preserved': True, 'native_failure_reproduced': 'original Japanese whitelist rejects ordinary ASCII; v0.1.3 still delegates ASCII to it', 'runtime_tested': False}
    audit.update(version='0.1.4', nameentry_repair=scope)
    save_json(ROOT / 'build_audit.json', audit)
    save_json(ROOT / 'exact_scope.json', scope)
    save_json(REPORT / '姓名输入修订_v0.1.4范围.json', scope)
    progress(_ptp_config.value('text_data_ff8d4739c9'))
    print(json.dumps(scope, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
