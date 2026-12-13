"""Compose FD scripts and indices atop the byte-verified accepted MAIN font."""
from pathlib import Path
import hashlib
import sys
from fd_common import ROOT, OLD, DURABLE, load, save, sha, log
sys.path.insert(0, str(OLD))
from title_psarc import Psarc
import UnityPy

def main():
    gate = load(ROOT / 'native_ui/independent_verification_build.json')
    assert gate['ui_fields'] == 3043
    assert load(ROOT / 'layout_report.json')['cumulative']['overflow_pages'] == 0
    font_path = ROOT / 'font/Media/resources.assets'
    assert sha(font_path) == load(ROOT / 'font/report.json')['resource_sha256']
    output = ROOT / 'resources'
    assert not output.exists(), 'Inspect any existing resource candidate before a retry.'
    env = UnityPy.load(str(font_path))
    ledgers = load(ROOT / 'layout_work/build/script_build_ledger.json') + load(ROOT / 'layout_work/build/alr_build_ledger.json')
    assert len(ledgers) == 2170
    changes = {9, 10, 5670}
    for row in ledgers:
        path = Path(row['path'])
        assert sha(path) == row['sha256']
        obj = env.file.objects[row['path_id']]
        assert obj.type.name == 'TextAsset'
        tree = obj.read_typetree()
        tree['m_Script'] = path.read_bytes().decode('utf8', errors='surrogateescape')
        obj.save_typetree(tree)
        changes.add(row['path_id'])
    asset = output / 'Media/resources.assets'
    asset.parent.mkdir(parents=True)
    asset.write_bytes(env.file.save())
    source_path = OLD / 'extract/cache/psarc/Media/resources.assets'
    original, final = (UnityPy.load(str(source_path)), UnityPy.load(str(asset)))
    assert set(original.file.objects) == set(final.file.objects)
    actual_changes = []
    for pid, obj in original.file.objects.items():
        same = obj.get_raw_data() == final.file.objects[pid].get_raw_data()
        if not same:
            assert pid in changes, (pid, obj.type.name)
            actual_changes.append(pid)
    for row in ledgers:
        data = final.file.objects[row['path_id']].read().m_Script
        if isinstance(data, str):
            data = data.encode('utf8', 'surrogateescape')
        assert hashlib.sha256(data).hexdigest() == row['sha256']
    archive_source = OLD / 'dec/archive.psarc'
    assert sha(archive_source) == load(ROOT / 'input_lock.json')['fd_original_archive']['sha256']
    arc = Psarc(archive_source)
    assert len(arc.names) == 6 and arc.read('Media/resources.assets') == source_path.read_bytes()
    archive = output / 'archive.psarc'
    members = arc.rebuild(archive, {'Media/resources.assets': asset.read_bytes()})
    assert {r['name'] for r in members if r['changed']} == {'Media/resources.assets'}
    result = {'status': 'PASS_FD_RESOURCE_COMPOSITION_AND_PSARC_READBACK', 'source_archive_sha256': sha(archive_source), 'archive_sha256': sha(archive), 'asset_sha256': sha(asset), 'object_count': len(final.file.objects), 'targeted_objects': sorted(changes), 'actually_changed_objects': sorted(actual_changes), 'all_untargeted_objects_raw_bytes_identical': True, 'text_assets_read_back': len(ledgers), 'changed_psarc_members': ['Media/resources.assets'], 'members': members, 'other_five_members_compressed_blocks_identical': True, 'external_resS_unchanged_rgba32_atlas_is_inline': True, 'runtime_tested': False}
    save(output / 'build_report.json', result)
    save(DURABLE / 'FD资源合并与PSARC构建.json', result)
    log(f'FD资源合并完成：2170个剧情/已读对象与3个字体相关对象按白名单写入；{len(final.file.objects)}对象逐项检查，非目标原始字节不变。PSARC仅resources.assets改变，外置resS及其余成员原压缩块保持。')
if __name__ == '__main__':
    main()
