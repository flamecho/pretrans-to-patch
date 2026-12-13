"""Read final delivered ZIP, apply its exact installer, and inspect the output."""
import _ptp_source_config_ff0a6e10c6 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile
from iso_patch_plan import WORK, sha, verify_iso
REPORT = Path(_ptp_config.value('input_93a1db3d96'))

def main():
    zip_report = json.loads((WORK / 'reports/release_zip_proof.json').read_text('utf-8'))
    archive = Path(zip_report['path'])
    assert sha(archive) == zip_report['sha256']
    scratch = WORK / 'build/final_zip_application'
    scratch.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive) as package:
        assert package.testzip() is None
        names = package.namelist()
        assert len(names) == len(set(names))
        assert set(names) == set(zip_report['members'])
        assert all(('/' not in n and '\\' not in n and (':' not in n) for n in names))
        sums = package.read('SHA256SUMS.txt').decode('utf-8-sig').splitlines()
        hashes = {line.split('  ', 1)[1]: line.split('  ', 1)[0] for line in sums}
        assert set(hashes) == set(names) - {'SHA256SUMS.txt'}
        for name in names:
            data = package.read(name)
            if name in hashes:
                assert hashlib.sha256(data).hexdigest() == hashes[name]
            (scratch / name).write_bytes(data)
        manifest = json.loads(package.read('发布清单.json').decode('utf-8-sig'))
        for name, row in manifest['files'].items():
            assert sha(scratch / name) == row['sha256'] and (scratch / name).stat().st_size == row['bytes']
    plan = json.loads((WORK / 'reports/iso_patch_plan.json').read_text('utf-8'))
    output = scratch / '包内工具生成_汉化.iso'
    result = subprocess.run([str(scratch / 'Jewelic_Nightmare_简体中文补丁_v1.0.0.exe'), plan['source'], str(output)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert result.returncode == 0, result.stdout.decode('utf-8', errors='replace')
    assert sha(output) == manifest['target']['target_sha256']
    proof = verify_iso(plan, output)
    proof.update(release_zip=str(archive), release_zip_sha256=zip_report['sha256'], actual_packaged_installer_applied=True, all_zip_hashes=True, zip_crc=True, source_hash_after=sha(plan['source']), installed_output_matches_release=True)
    assert proof['source_hash_after'] == plan['source_sha256']
    destination = WORK / 'reports/final_zip_application_proof.json'
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copyfile(destination, REPORT / '最终核验' / destination.name)
    report = REPORT / '补丁交付报告_v1.0.0.md'
    with report.open('a', encoding='utf-8') as stream:
        stream.write(f"\n## 最终ZIP实际应用\n\n已重新打开交付ZIP，检查CRC及全部文件哈希，并直接使用包内EXE和差分数据在隔离目录生成汉化ISO。\n输出SHA256：`{proof['sha256']}`；原版哈希保持。独立ISO结构与允许范围之外的原始字节一致。\n仍未运行游戏、模拟器或实机，runtime_tested=false。\n")
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat()
    intake_path = WORK / 'reports/project-intake.json'
    intake = json.loads(intake_path.read_text('utf-8'))
    intake.update(phase='DELIVERED_STATIC_VERIFIED_AWAITING_USER_ACCEPTANCE', updated_at=stamp, final_zip_application_verified=True, cleanup_performed=False)
    intake_path.write_text(json.dumps(intake, ensure_ascii=False, indent=2), encoding='utf-8')
    shutil.copyfile(intake_path, REPORT / '最终核验' / 'project-intake.json')
    with Path(_ptp_config.value('input_c695abe850')).open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {stamp}《Jewelic Nightmare PSP》v1.0.0差分补丁已交付：{archive}；SHA256 {zip_report['sha256']}{_ptp_config.value('text_data_5719e2c2fd')}")
    print(json.dumps({k: v for k, v in proof.items() if k != 'untouched_files'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
