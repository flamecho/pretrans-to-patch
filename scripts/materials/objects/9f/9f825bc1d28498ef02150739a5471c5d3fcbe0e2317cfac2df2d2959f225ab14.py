"""Reorder two BEA payload sets; freeze every compressed member byte."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import copy
import json
import struct
import zipfile
from pathlib import Path
from native_bea_stream_guard import asset_nodes, reorder_encoded_payloads, stream_contracts
from patch_codecs import members, unpack
from project_io import REPORT, WORK, progress, save_json, sha

def main():
    old_release = json.loads((WORK / 'analysis/bootfix_v011/release_final.json').read_text(encoding='utf-8'))
    assert sha(Path(old_release['path']).read_bytes()) == old_release['sha256']
    stage = WORK / 'build/bootfix_v012/stage'
    assert not stage.exists(), 'Refusing to overwrite a build attempt'
    audit = copy.deepcopy(json.loads((WORK / 'analysis/build_audit.json').read_text(encoding='utf-8')))
    changes, payload_equal = ([], 0)
    with zipfile.ZipFile(old_release['path']) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['resources'] == audit['resources']
        for row in audit['resources']:
            before = archive.read(row['path'])
            assert sha(before) == row['sha256'] and len(before) == row['bytes']
            issues = stream_contracts(before)['issues']
            after = reorder_encoded_payloads(before) if issues else before
            assert not stream_contracts(after)['issues']
            old_nodes, new_nodes = (asset_nodes(before), asset_nodes(after))
            old_members = {m[0]: m for m in members(before)}
            new_members = {m[0]: m for m in members(after)}
            assert old_members.keys() == new_members.keys()
            for name, old in old_members.items():
                new = new_members[name]
                assert old[:3] == new[:3] and old[4] == new[4]
                assert before[old[3]:old[3] + old[1]] == after[new[3]:new[3] + new[1]]
                assert unpack(before, old) == unpack(after, new)
                payload_equal += 1
            if issues:
                prefix_size = min((n['offset'] for n in old_nodes))
                old_prefix = bytearray(before[:prefix_size])
                new_prefix = bytearray(after[:prefix_size])
                for left, right in zip(old_nodes, new_nodes):
                    assert left['name'] == right['name'] and left['node'] == right['node']
                    struct.pack_into('<Q', old_prefix, left['node'] + 32, 0)
                    struct.pack_into('<Q', new_prefix, right['node'] + 32, 0)
                assert old_prefix == new_prefix, 'Only ASST payload file pointers may change in metadata'
                changes.append({'path': row['path'], 'before_sha256': row['sha256'], 'after_sha256': sha(after), 'before_bytes': len(before), 'after_bytes': len(after), 'order_violations_fixed': len(issues), 'encoded_and_decoded_member_bytes_equal': True, 'metadata_only_payload_offsets_changed': True})
            row.update(sha256=sha(after), bytes=len(after))
            destination = stage / row['path']
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as handle:
                handle.write(after)
    assert {r['path'].rsplit('/', 1)[1] for r in changes} == {'script.nxonnx32.bea', 'lua.nxonnx32.bea'}
    assert sum((r['order_violations_fixed'] for r in changes)) == 41
    evidence = {'version': '0.1.2', 'baseline_version': '0.1.1', 'baseline_sha256': old_release['sha256'], 'changed_resources': changes, 'unchanged_resource_files': 30, 'all_encoded_members_preserved': payload_equal, 'font_wording_wrap_lua_instructions_ui_voice_and_branches_equal_to_v011': True, 'runtime_tested': False}
    audit.update(version='0.1.2', native_stream_repair=evidence)
    save_json(WORK / 'analysis/bootfix_v012/build_audit.json', audit)
    save_json(WORK / 'analysis/bootfix_v012/exact_scope.json', evidence)
    save_json(REPORT / '黑屏排查/v0.1.2修订范围.json', evidence)
    progress(f'v0.1.2资源已重建：仅主脚本和Lua两包重排，修正41处物理顺序倒退；30文件完全不变，全部{payload_equal}个成员的压缩字节及解码内容与v0.1.1完全相同。开始独立回读。')
    print(json.dumps(evidence, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
