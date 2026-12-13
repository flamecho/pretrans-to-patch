"""Record the verified release without changing its immutable ZIP bytes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import json
import shutil
import zipfile
from pathlib import Path
from project_io import WORK, REPORT, progress, save_json, sha, update_state

def main():
    release = json.loads((WORK / 'analysis/release_candidate.json').read_text(encoding='utf-8'))
    verification = json.loads((WORK / 'analysis/release_readback.json').read_text(encoding='utf-8'))
    assert verification['passed'] and verification['all_zip_members_hash_verified']
    path = Path(release['path'])
    assert path.is_file() and sha(path.read_bytes()) == release['sha256']
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read('发布清单.json'))
        build = json.loads((WORK / 'analysis/build_audit.json').read_text(encoding='utf-8'))
        assert manifest['resources'] == build['resources'] and manifest['runtime_tested'] is False
        assert len(z.namelist()) == 38
        instruction_bytes = z.read('安装说明.txt')
        for r in manifest['resources']:
            assert sha(z.read(r['path'])) == r['sha256']
    checksum = f"{release['sha256']}  {path.name}\n"
    checksum_path = path.with_suffix('.zip.sha256')
    instructions = path.with_name(path.stem + '_安装说明.txt')
    for destination, data in ((checksum_path, checksum.encode('utf-8')), (instructions, instruction_bytes)):
        if destination.exists():
            assert destination.read_bytes() == data
        else:
            destination.write_bytes(data)
    evidence = REPORT / '核验证据'
    evidence.mkdir(parents=True, exist_ok=True)
    copies = _ptp_config.value('copies_325426e7fe')
    for source, target in copies.items():
        shutil.copy2(WORK / source, evidence / target)
        assert (WORK / source).read_bytes() == (evidence / target).read_bytes()
    release.update(readback_pending=False, static_verified=True, accepted_by_user=False, checksum_file=str(checksum_path), instructions=str(instructions))
    save_json(REPORT / '正式发布.json', release)
    save_json(WORK / 'analysis/release_final.json', release)
    report = f"{_ptp_config.value('text_data_915a7a1fea')}{path}`\n- 大小：{release['bytes']:,}字节（约{release['bytes'] / 1048576:.2f} MiB）。\n- SHA-256：`{release['sha256']}{_ptp_config.value('text_data_8942c1a2f7')}{WORK}`。\n"
    (REPORT / '发布报告_v0.1.0_20261207.md').write_text(report, encoding='utf-8')
    update_state(stage='release_ready_static_verified_awaiting_user_acceptance', patch_produced=True, runtime_tested=False, static_verified=True, release=release, pending=['User runtime acceptance'], final_font_mappings=8288, final_required_character_count=3312, context_review_status='structural matching plus targeted names/macros/corruption/quotes/orthography; no full human proofreading claim')
    progress(f"v0.1.0制作完成：正式ZIP全部38成员及32运行资源已独立回读通过；SHA256 {release['sha256']}。补丁已在指定NS目录，安装说明/校验文件及发布报告已保存；未启动游戏，待用户运行验收，工作区未清理。")
    print(json.dumps(release, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
