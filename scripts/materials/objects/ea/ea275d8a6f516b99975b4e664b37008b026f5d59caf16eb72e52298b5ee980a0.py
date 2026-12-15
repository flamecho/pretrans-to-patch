"""Retain isolated overlay/restore evidence and durable delivery records."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from project import *
import shutil
import zipfile
from pathlib import PurePosixPath

def checked_copy(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)
    assert sha(source.read_bytes()) == sha(dest.read_bytes())

def main():
    verification = json.loads((WORK / 'build/final_zip_verification.json').read_text('utf-8'))
    assert verification['status'] == 'PASS'
    package = Path(verification['archive'])
    assert sha(package.read_bytes()) == verification['archive_sha256']
    test = WORK / 'deployment_check_v1_1_0'
    assert not test.exists(), 'Inspect previous deployment check before repeating writes.'
    test.mkdir()
    active = test / 'active_runtime'
    backup = test / 'backup'
    removed = test / 'removed_new_ips'
    assert all((p.resolve().is_relative_to(WORK.resolve()) for p in (test, active, backup, removed)))
    prefix = 'atmosphere/contents/0100C1E0102B8000/romfs/CONTENTS/'
    baseline = {}
    for name in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk'):
        source = WORK / 'source_cpk' / name
        baseline[prefix + name] = sha(source.read_bytes())
        checked_copy(source, active / prefix / name)
        checked_copy(source, backup / prefix / name)
    applied = []
    with zipfile.ZipFile(package) as z:
        manifest = json.loads(z.read('PATCH_MANIFEST.json'))
        assert {r['path'] for r in manifest['payloads']} == set(verification['runtime_payloads'])
        for r in manifest['payloads']:
            pure = PurePosixPath(r['path'])
            assert not pure.is_absolute() and '..' not in pure.parts
            target = active / Path(r['path'])
            assert target.resolve().is_relative_to(test.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(r['path']))
            assert sha(target.read_bytes()) == r['sha256']
            applied.append({'path': r['path'], 'sha256': r['sha256']})
    for name, digest in baseline.items():
        checked_copy(backup / name, active / name)
        assert sha((active / name).read_bytes()) == digest
    ips = next((r['path'] for r in applied if r['path'].endswith('.ips')))
    withdrawn = removed / Path(ips).name
    withdrawn.parent.mkdir(parents=True, exist_ok=True)
    assert (active / ips).resolve().is_relative_to(test.resolve()) and withdrawn.resolve().is_relative_to(test.resolve())
    (active / ips).rename(withdrawn)
    assert not (active / ips).exists() and withdrawn.exists()
    assert sha(package.read_bytes()) == verification['archive_sha256']
    deployment = {'status': 'PASS', 'type': 'isolated manual file overlay and restore; no game execution', 'scratch': str(test), 'applied': applied, 'restored_original_cpk_hashes': baseline, 'new_ips_withdrawn_to_retained_test_folder': str(withdrawn), 'final_zip_untouched': True, 'source_game_tree_untouched': True, 'runtime_tested': False}
    dump('build/deployment_copy_check.json', deployment)
    REPORT.mkdir(parents=True, exist_ok=True)
    records = ['source_identity.json', 'font_approval.json', 'font_sources.json', 'progress.md', 'wording_review/state.json', 'wording_review/supplement_ledger.json', 'wording_review/reviewed_macro_targets.json', 'layout/report.json', 'layout/audit.json', 'layout/semantic_review.json', 'native_analysis/approved_fonts_native_proof.json', 'native_analysis/dictionary_proof.json', 'native_analysis/scope_review.json', 'build/resource_report.json', 'build/input_manifest.json', 'build/native_save_label.json', 'build/packaged_zip.json', 'build/final_zip_verification.json', 'build/final_script_readback.json', 'build/deployment_copy_check.json']
    records.remove('wording_review/reviewed_macro_targets.json')
    records.append('reviewed_macro_targets.json')
    for name in records:
        checked_copy(WORK / name, REPORT / name)
    snapshot = REPORT / '本次脚本'
    for source in WORK.glob('*.py'):
        checked_copy(source, snapshot / source.name)
    checked_copy(WORK / 'font_previews/proposal_v2/三套字体_十字对比.png', REPORT / '已批准三套字体_十字对比.png')
    checked_copy(WORK / 'font_previews/批准字体_原生正文十字间距.png', REPORT / '正文原生十字间距_非游戏截图.png')
    layout = json.loads((WORK / 'layout/report.json').read_text('utf-8'))
    report = f"{_ptp_config.value('text_data_3035bbc14c')}{package}\n- 字节数：{verification['archive_bytes']}\n- SHA-256：{verification['archive_sha256']}\n- 原始游戏、译库、旧成品与当前工作目录均保留；没有启动游戏、模拟器或实机，没有删除或移入回收站任何项目资料。\n- 工作目录：{WORK}\n- 共享字体与许可证：{ROOT / 'resources/fonts/Shinobi_NS_candidates_20261205'}{_ptp_config.value('text_data_52115baef0')}{layout['maximum_rows']}{_ptp_config.value('text_data_d73a924204')}{verification['preserved_old_release_sha256']}{_ptp_config.value('text_data_a2c1fef0e8')}"
    (REPORT / '交付报告_v1.1.0.md').write_text(report, encoding='utf-8')
    sidecar = package.with_suffix('.验证报告.json')
    assert not sidecar.exists()
    sidecar.write_text(json.dumps({'verification': verification, 'isolated_deployment': deployment}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    sums = package.with_suffix('.sha256.txt')
    assert not sums.exists()
    sums.write_text(verification['archive_sha256'] + '  ' + package.name + '\n', encoding='utf-8')
    progress(_ptp_config.value('text_data_8ab1fe5eab'))
    checked_copy(WORK / 'progress.md', REPORT / 'progress.md')
    assert sha(package.read_bytes()) == verification['archive_sha256']
    print(json.dumps({'patch': str(package), 'report': str(REPORT / '交付报告_v1.1.0.md'), 'verification_sidecar': str(sidecar), 'sha256': verification['archive_sha256'], 'bytes': verification['archive_bytes'], 'runtime_tested': False, 'workspace_preserved': True}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
