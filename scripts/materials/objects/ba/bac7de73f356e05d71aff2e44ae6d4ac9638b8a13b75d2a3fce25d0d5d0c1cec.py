"""Build only FD script/index objects atop the approved native font resource."""
from __future__ import annotations
import argparse
import collections
import hashlib
from pathlib import Path
from project import ROOT, SOURCE_ASSET, load, save, sha, log
from title_psarc import Psarc
import UnityPy

def pack():
    out = ROOT / 'build/payload_resources/Media'
    asset_path, stream_path = (out / 'resources.assets', out / 'resources.assets.resS')
    verified = load(ROOT / 'build/resource_build_verification.json')
    assert sha(SOURCE_ASSET) == verified['source_asset_sha256']
    assert sha(asset_path) == verified['final_asset_sha256']
    assert sha(stream_path) == verified['final_stream_sha256']
    psarc_source = ROOT / 'dec/archive.psarc'
    source_archive = Psarc(psarc_source)
    assert len(source_archive.names) == 6 and source_archive.count == 7
    assert source_archive.read('Media/resources.assets') == SOURCE_ASSET.read_bytes()
    replacements = {'Media/resources.assets': asset_path.read_bytes(), 'Media/resources.assets.resS': stream_path.read_bytes()}
    archive_path = ROOT / 'build/payload/archive.psarc'
    proof = source_archive.rebuild(archive_path, replacements)
    assert {r['name'] for r in proof if r['changed']} == set(replacements)
    save(ROOT / 'build/psarc_build_verification.json', {'source_sha256': sha(psarc_source), 'patched_sha256': sha(archive_path), 'members': proof, 'all_untargeted_compressed_blocks_byte_identical': True, 'runtime_tested': False})
    log('正式PSARC已构建并回读：仅两个资源成员改变，其余四个文件成员及名称表压缩块保持。')

def main():
    assert not load(ROOT / 'translation/frozen_pending.json')
    assert not load(ROOT / 'translation/inline_alignment_pending.json')
    assert not load(ROOT / 'build/script_layout_overflows.json')
    assert load(ROOT / 'build/native_cumulative_summary.json')['overflow_pages'] == 0
    assert load(ROOT / 'build/managed_independent_verification.json')['literal_sites_checked'] == 3039
    font_path = ROOT / 'build/font_native/Media/resources.assets'
    env = UnityPy.load(str(font_path))
    changes = {5670, 10}
    ledgers = load(ROOT / 'build/script_build_ledger.json') + load(ROOT / 'build/alr_build_ledger.json')
    assert len(ledgers) == 2170
    for row in ledgers:
        path = Path(row['path'])
        assert sha(path) == row['sha256']
        obj = env.file.objects[row['path_id']]
        assert obj.type.name == 'TextAsset'
        tree = obj.read_typetree()
        tree['m_Script'] = path.read_bytes().decode('utf8', errors='surrogateescape')
        obj.save_typetree(tree)
        changes.add(row['path_id'])
    out = ROOT / 'build/payload_resources/Media'
    out.mkdir(parents=True, exist_ok=True)
    asset_path = out / 'resources.assets'
    asset_path.write_bytes(env.file.save())
    stream_path = out / 'resources.assets.resS'
    stream_path.write_bytes((font_path.parent / 'resources.assets.resS').read_bytes())
    source = UnityPy.load(str(SOURCE_ASSET))
    check = UnityPy.load(str(asset_path))
    assert set(source.file.objects) == set(check.file.objects)
    changed_ids, untouched = ([], 0)
    for pid, original in source.file.objects.items():
        final = check.file.objects[pid]
        same = original.get_raw_data() == final.get_raw_data()
        if pid not in changes:
            assert same, ('unexpected object changed', pid, original.type.name)
            untouched += 1
        elif not same:
            changed_ids.append(pid)
    for row in ledgers:
        obj = check.file.objects[row['path_id']].read()
        payload = obj.m_Script if isinstance(obj.m_Script, bytes) else obj.m_Script.encode('utf8', 'surrogateescape')
        assert hashlib.sha256(payload).hexdigest() == row['sha256']
    save(ROOT / 'build/resource_build_verification.json', {'source_asset_sha256': sha(SOURCE_ASSET), 'final_asset_sha256': sha(asset_path), 'final_stream_sha256': sha(stream_path), 'object_count': len(check.file.objects), 'all_untargeted_objects_byte_identical': True, 'untargeted_count': untouched, 'targeted_objects': sorted(changes), 'actually_changed_objects': sorted(changed_ids), 'text_assets_readback': len(ledgers), 'runtime_tested': False})
    log(f'正式资源已构建：{len(ledgers)}个剧本/索引对象全部回读，{untouched}个非目标对象字节不变。')
    pack()
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--pack-only', action='store_true')
    args = parser.parse_args()
    pack() if args.pack_only else main()
