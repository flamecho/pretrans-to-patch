"""Complete the archive gate after resolving the user's moved source path."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
from archive_closeout import WORK, REPORT, CLOSEOUT, SKILL, CASE, DELIVERY, sha_file, save, record, copy_checked

def main():
    assert not (CLOSEOUT / 'archive-gate.json').exists()
    recovery = json.loads((CLOSEOUT / '本作可复现归档清单.json').read_text('utf-8'))
    assert sha_file(Path(recovery['archive'])) == recovery['sha256']
    sdk = json.loads((CLOSEOUT / '保留的编译工具SDK.json').read_text('utf-8'))
    assert sha_file(Path(sdk['archive'])) == sdk['sha256']
    original = Path(_ptp_config.value('input_8c060e3c0a'))
    assert sha_file(original) == '4a6bbd0cbac6d144cd5fb31d4aa756c761e4cda3e1e93e204d675aac12a42800'
    accepted = DELIVERY / 'スカーレッドライダーゼクス_STARDUST_LOVERS_PSP_简体中文补丁_v0.1.3.zip'
    assert sha_file(accepted) == 'f3d6c1bdb39bf4bb3bdee616ce86ac6a400ba3aa1c51d45672344dd06bf5bc80'
    protected_paths = [original, Path(_ptp_config.value('input_8c79bc80ca'))]
    protected_paths.extend(DELIVERY.glob('スカーレッドライダーゼクス_STARDUST_LOVERS_PSP_简体中文补丁_*.zip'))
    protected_paths.extend((p for p in Path(_ptp_config.value('input_f9ccac67c4')).iterdir() if p.is_file()))
    protected = [{'path': str(p), 'size': p.stat().st_size, 'sha256': sha_file(p)} for p in sorted(set(protected_paths))]
    save(CLOSEOUT / 'protected-files.json', {'files': protected})
    acceptance = {'user_accepted': True, 'accepted_at': '2026-12-07', 'version': '0.1.3', 'runtime_tested': False, 'release': next((p for p in protected if p['path'] == str(accepted))), 'cleanup_authorized': True, 'standing_psp_template_required': True, 'source_inputs_and_deliveries_preserved': True, 'original_source_current_path': str(original), 'old_source_path_not_restored': True}
    save(CLOSEOUT / '用户验收记录.json', acceptance)
    save(CASE / 'closeout/用户验收记录.json', acceptance)
    (CASE / 'SOURCE-NOTES.md').write_text(_ptp_config.value('input_bde86cfdf1'), 'utf-8')
    copied = [{'path': str(p), 'size': p.stat().st_size, 'sha256': sha_file(p)} for p in CASE.rglob('*') if p.is_file()]
    for name in ['模板EXE嵌入身份核验.json', '技能与模板检查.json']:
        source = CLOSEOUT / '模板验证' / name
        assert source.exists(), name
        copied.append(copy_checked(source, CASE / 'template-validation' / name))
    save(CLOSEOUT / '技能案例归档清单.json', {'files': copied})
    paths = [Path(recovery['archive']), CLOSEOUT / '本作可复现归档清单.json', Path(sdk['archive']), CLOSEOUT / '保留的编译工具SDK.json', CLOSEOUT / 'protected-files.json', CLOSEOUT / '用户验收记录.json', CLOSEOUT / '技能案例归档清单.json']
    paths.extend((Path(p['path']) for p in copied))
    paths.extend((p for p in (SKILL / 'assets/psp-iso-patcher-template').iterdir() if p.is_file()))
    paths.extend((SKILL / p for p in ['SKILL.md', 'references/psp-iso-patcher-template.md', 'references/cases/srxfd-psp-20261207.md', 'references/psp-disc-and-patcher-workflow.md', 'references/reusable-assets.md', 'references/native-bitmap-baseline-regressions.md']))
    save(CLOSEOUT / 'archive-gate.json', {'status': 'PASS', 'files': [{'path': str(p), 'sha256': sha_file(p)} for p in sorted(set(paths))]})
    record(f"归档门禁已完成：本作可复现ZIP{len(recovery['members'])}项、技能案例{len(copied)}项及工具模板/SDK均已冻结；原ISO现存“做完了”目录且SHA与原始一致，未恢复旧路径。准备只回收本作临时工作区。")
    print(json.dumps({'status': 'PASS', 'case_files': len(copied), 'recovery_members': len(recovery['members']), 'original_source_current_path': str(original)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
