"""Save the confirmed artifact receipt and durable audit evidence, without cleanup."""
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
WORK = Path(__file__).resolve().parent
VERSION = '1.1.1'
OUT = Path(_ptp_config.value('input_8f621fb130'))
PACKAGE = OUT / f'[NS-JP]ソラユメ_v{VERSION}_简体中文补丁_20261205.zip'
REPORTS = Path(_ptp_config.value('input_59632b5928'))
STEM = f'[NS-JP]ソラユメ_补译排版_v{VERSION}_20261205'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    verified = json.loads((WORK / 'final_verification.json').read_text('utf-8'))
    assert Path(verified['package']) == PACKAGE and verified['status'] == 'PASS'
    assert sha(PACKAGE) == verified['package_sha256'] and verified['runtime_tested'] is False
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    evidence = REPORTS / STEM
    evidence.mkdir(exist_ok=False)
    status = {'stage': 'released_pending_user_runtime_acceptance', 'last_updated': stamp, 'patch_produced': True, 'patch_version': VERSION, 'output': str(PACKAGE), 'bytes': PACKAGE.stat().st_size, 'sha256': sha(PACKAGE), 'runtime_tested': False, 'user_runtime_acceptance': False, 'font_preview_approved_revision': 4, 'final_verification': str(evidence / 'final_verification.json'), 'protected_sources_and_old_releases_preserved': True, 'cleanup_performed': False, 'workspace_retained': str(WORK)}
    write_json(WORK / 'FINAL_RELEASE.json', status)
    checkpoint = json.loads((WORK / 'FONT_APPROVAL_CHECKPOINT.json').read_text('utf-8'))
    checkpoint.update(status='APPROVED_V4_PATCH_RELEASED_PENDING_RUNTIME_ACCEPTANCE', last_updated=stamp, translation_context_review_pending=False, native_ui_and_default_names_pending=False, patch_produced=True, patch_output=str(PACKAGE), final_report=str(REPORTS / (STEM + '.md')), runtime_tested=False, user_runtime_acceptance=False)
    write_json(WORK / 'FONT_APPROVAL_CHECKPOINT.json', checkpoint)
    scope = json.loads((WORK / 'scope_inventory_summary.json').read_text('utf-8'))
    scope.update(last_updated=stamp, pending=['用户运行验收；本次不启动游戏或主机'], font_approval='APPROVED_V4', patch_produced=True, patch_output=str(PACKAGE), native_visible_translated=576, unplanned_live_display_literals=0, disabled_debug_literals_preserved=114, complete_romfs_inventory='romfs_carrier_coverage.json', runtime_tested=False)
    write_json(WORK / 'scope_inventory_summary.json', scope)
    files = ['FINAL_RELEASE.json', 'source_verification.json', 'translation_audit.json', 'scope_inventory_summary.json', 'romfs_file_inventory.json', 'romfs_carrier_coverage.json', 'final_script_coverage.json', 'text_plan/wording_changes.json', 'text_plan/unresolved_controls.json', 'text_plan/nameplate_coverage.json', 'layout_ready/proof.json', 'layout_ready/height_review.json', 'payload_ready/proof.json', 'native_translation_ledger.json', 'native_ready/proof.json', 'fonts_ready/proof.json', 'native_encoding_cpu_proof.json', 'native_layout_cpu_proof.json', 'native_loader_cpu_proof.json', 'final_verification.json', 'FONT_APPROVAL_CHECKPOINT.json', 'FONT_APPROVAL_USER_RECORD.json', 'previews/v4/font_approval_plan.json', 'previews/v4/independent_preview_verification.json', 'final_typography_static.json', 'final_typography_static.png', 'layout_phrase_review.txt']
    for name in files:
        src = WORK / name
        assert src.is_file(), src
        dst = evidence / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        assert sha(src) == sha(dst)
    sources = ['prepare_text_targets.py', 'wrap_frozen_text.py', 'compile_patch_payload.py', 'build_approved_fonts.py', 'build_native_patch.py', 'review_final_scope.py', 'verify_release.py', 'verify_native_loader.py', 'verify_native_encoding.py', 'probe_native_layout.py', 'render_final_typography_check.py', 'package_release.py', 'finalize_release_record.py']
    for name in sources:
        destination = evidence / 'source_snapshots' / name
        destination.parent.mkdir(exist_ok=True)
        shutil.copy2(WORK / name, destination)
    (evidence / 'source_snapshots/README.txt').write_text('本作、版本锁定的构建与校验源码快照，仅供审计和复用时参考。\n实际可运行工程仍保留在：' + str(WORK) + '\n快照依赖工作工程的原始资源、审定台账和目录结构；本作地址、宽度、字格与字体参数不是其他游戏的通用规则。\n', encoding='utf-8')
    with zipfile.ZipFile(PACKAGE) as z:
        for member in ('manifest.json', '安装说明.txt', '补译与验证说明.txt', 'SHA256SUMS.txt'):
            (evidence / member).write_bytes(z.read(member))
    layout = json.loads((WORK / 'layout_ready/proof.json').read_text('utf-8'))
    report = f"# ソラユメ NS 简体中文补译与排版 v{VERSION}\n\n记录时间：{stamp}。状态：补丁已生成并独立校验，等待用户运行验收。**runtime_tested: false**。\n\n## 成品\n\n- ZIP：`{PACKAGE}`\n- 大小：{PACKAGE.stat().st_size:,} 字节。\n- SHA-256：`{sha(PACKAGE)}{_ptp_config.value('text_data_eaff14b1a6')}{layout['counts']['pages_evaluated_above_15']}条主消息触发长度评估，\n{layout['counts']['records_with_new_soft_breaks']}{_ptp_config.value('text_data_5f99fd697b')}{verified['layout']['lines_checked']:,}{_ptp_config.value('text_data_6a55b920bc')}{evidence}`。\n完整冻结文本、布局记录、原始资源、工具依赖、字体来源/许可及各候选仍在工作目录 `{WORK}`。\n本次封包后的初始v1.1.0候选已移入工作目录 `unreleased_initial_static_candidate` 留存，最终使用v{VERSION}{_ptp_config.value('text_data_1f11b28c94')}"
    report_path = REPORTS / (STEM + '.md')
    assert not report_path.exists()
    report_path.write_text(report, encoding='utf-8')
    (WORK / 'README.md').write_text(f"# ソラユメ：补译与排版修订\n\n当前状态：v{VERSION}已交付，等待用户运行验收。runtime_tested: false。\n\n补丁：`{PACKAGE}`\n\nSHA-256：`{sha(PACKAGE)}`\n\n最终报告：`{report_path}`\n\n持久证据：`{evidence}{_ptp_config.value('text_data_fd4bb722db')}", encoding='utf-8')
    checksum = OUT / (PACKAGE.name + '.sha256')
    with checksum.open('x', encoding='utf-8') as stream:
        stream.write(f'{sha(PACKAGE)}  {PACKAGE.name}\n')
    delivery_report = OUT / (STEM + '_静态验证.md')
    assert not delivery_report.exists()
    shutil.copy2(report_path, delivery_report)
    index = {str(p.relative_to(evidence)).replace('\\', '/'): {'bytes': p.stat().st_size, 'sha256': sha(p)} for p in sorted(evidence.rglob('*')) if p.is_file()}
    write_json(evidence / 'EVIDENCE_MANIFEST.json', index)
    log = Path(_ptp_config.value('input_81fc8f79b5'))
    with log.open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {stamp}《ソラユメ》v{VERSION}已交付：{PACKAGE}；{PACKAGE.stat().st_size:,}字节；SHA-256 {sha(PACKAGE)}。407脚本、附录、576原生显示文字、{verified['layout']['lines_checked']:,}行静态度量及最终ZIP独立回读完成。字体v4样本一致。runtime_tested:false，等待用户运行验收；保留旧版与工作资料，未清理。最终报告：{report_path}。\n")
    write_json(WORK / 'PROGRESS_STATE.json', {'stop': True, 'phase': f'v{VERSION}已交付，独立回读通过，待用户运行验收', 'completed': stamp})
    print(json.dumps({**status, 'report': str(report_path), 'evidence': str(evidence), 'delivery_report': str(delivery_report)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
