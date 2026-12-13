"""Restore native UTF-16 CRLF in localized LTE scripts; no program rewrite."""
from pathlib import Path
from collections import Counter
import json
import sys
from project import WORK, DURABLE, DEPS, log, save, sha
sys.path.insert(0, str(DEPS))
import UnityPy
from title_psarc import Psarc
from extract_visible_records import parse
from write_translated_scripts import control_signature

def script_bytes(obj):
    return obj.read_typetree()['m_Script'].encode('utf-8', errors='surrogateescape')

def main():
    output = WORK / 'repair_crlf_resources_20261205'
    assert not output.exists(), 'Never overwrite an existing repair candidate.'
    assert sha(WORK / 'build/Media/resources.assets') == '8641ae771c0064bf222bd8366a0db3ab587fa5301c0cca5ee33bba697eb569a1'
    assert sha(WORK / 'build/archive.psarc') == 'cb98ecca4bc70b95332873d1b7d062f4c59783fc2423e145764342baaf42b9ab'
    output.mkdir()
    (output / 'Media').mkdir()
    script_readback = output / 'script_readback'
    script_readback.mkdir()
    env = UnityPy.load(str(WORK / 'build/Media/resources.assets'))
    objects = {obj.path_id: obj for obj in env.objects}
    original_env = UnityPy.load(str(WORK / 'psarc/Media/resources.assets'))
    originals = {obj.path_id: obj for obj in original_env.objects}
    before = {pid: obj.get_raw_data() for pid, obj in objects.items()}
    ledger = json.loads((WORK / 'script_build_ledger.json').read_text('utf-8'))
    expected = {}
    proof = []
    counts = Counter()
    for row in ledger:
        pid = row['path_id']
        source_bytes = script_bytes(originals[pid])
        old_bytes = script_bytes(objects[pid])
        assert source_bytes[:2] == old_bytes[:2] == b'\xff\xfe'
        source = source_bytes[2:].decode('utf-16le')
        old = old_bytes[2:].decode('utf-16le')
        assert '\r' not in old, pid
        assert source.count('\r\n') == source.count('\r') == source.count('\n'), pid
        assert source.count('\r\n') > 0, pid
        fixed = old.replace('\n', '\r\n')
        assert fixed.replace('\r\n', '\n') == old
        assert control_signature(source) == control_signature(old) == control_signature(fixed), pid
        payload = b'\xff\xfe' + fixed.encode('utf-16le')
        tree = objects[pid].read_typetree()
        assert tree['m_Name'] == row['script']
        tree['m_Script'] = payload.decode('utf-8', errors='surrogateescape')
        objects[pid].save_typetree(tree)
        expected[pid] = payload
        counts['source_crlf'] += source.count('\r\n')
        counts['previous_lf'] += old.count('\n')
        counts['repaired_crlf'] += fixed.count('\r\n')
        proof.append({'path_id': pid, 'name': row['script'], 'old_payload_bytes': len(old_bytes), 'new_payload_bytes': len(payload), 'source_crlf': source.count('\r\n'), 'fixed_crlf': fixed.count('\r\n'), 'only_added_carriage_returns': True})
    assets = output / 'Media/resources.assets'
    assets.write_bytes(next(iter(objects.values())).assets_file.save())
    actual_env = UnityPy.load(str(assets))
    actual = {obj.path_id: obj for obj in actual_env.objects}
    assert set(actual) == set(objects)
    changed = {pid for pid in actual if actual[pid].get_raw_data() != before[pid]}
    assert changed == set(expected)
    frozen = json.loads((WORK / 'script_translation_frozen.json').read_text('utf-8'))
    frozen_by_id = {}
    for row in frozen:
        frozen_by_id.setdefault(row['path_id'], []).append(row)
    inventory = {row['path_id']: row for row in json.loads((WORK / 'textasset_inventory.json').read_text('utf-8'))}
    field_count = 0
    for row in ledger:
        pid = row['path_id']
        payload = script_bytes(actual[pid])
        assert payload == expected[pid]
        text = payload[2:].decode('utf-16le')
        assert text.count('\r\n') == text.count('\r') == text.count('\n')
        path = script_readback / f'{pid}.txt'
        path.write_bytes(text.encode('utf-8'))
        reread = parse({**inventory[pid], 'path': str(path)})
        assert len(reread) == len(frozen_by_id[pid]), pid
        for source, restored in zip(frozen_by_id[pid], reread):
            assert (source['id'], source['role'], source['target']) == (restored['id'], restored['role'], restored['source']), source['id']
            field_count += 1
    archive = output / 'archive.psarc'
    psarc_proof = Psarc(WORK / 'dec/archive.psarc').rebuild(archive, {'Media/resources.assets': assets.read_bytes()})
    reopened = Psarc(archive)
    assert reopened.read('Media/resources.assets') == assets.read_bytes()
    assert all((actual[pid].get_raw_data() == before[pid] for pid in (10, 4384)))
    report = {'status': 'native_crlf_resource_repair_static_verified_runtime_pending', 'archive': str(archive), 'archive_sha256': sha(archive), 'archive_bytes': archive.stat().st_size, 'resources': str(assets), 'resources_sha256': sha(assets), 'resources_bytes': assets.stat().st_size, 'script_objects': len(expected), 'frozen_fields_reverified': field_count, 'newline_counts': dict(counts), 'all_non_script_objects_byte_identical_release': True, 'approved_font_texture_bytes_unchanged': True, 'script_changes_only_lf_to_native_crlf': True, 'names_controls_branches_pages_and_frozen_wording_unchanged': True, 'program_files_modified': False, 'runtime_tested': False, 'bootability_verified': False, 'engine_reader_evidence': ['IO.StdioFileMediator.ReadString advances UTF16(line)+4.', 'Scenario.BlockSearcher.Search scans exact UTF16 CRLF after // comments.'], 'intended_install_program_state': 'restore exact original Assembly-CSharp.dll; no new managed helpers or native module installed', 'ui_translation_limit': 'Managed-resident UI translations need separate native-compatible resource design; not a complete UI release.', 'psarc_members': psarc_proof}
    save(output / 'repair_manifest.json', report)
    save(output / 'script_crlf_proof.json', proof)
    save(DURABLE / 'Vita3K启动排查_20261205/原生CRLF脚本资源修复_构建.json', report)
    log(f'原生CRLF资源候选已重建：{len(expected)}脚本仅LF→CRLF，{field_count}显示字段重新提取与冻结译文一致；字体/纹理/非脚本对象逐字节保留，PSARC重开通过。原程序不改，尚未安装或运行；等待独立原读取逻辑负对照。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
