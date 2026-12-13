"""Preserve delivery evidence and close the required progress record."""
import _ptp_source_config_2e42e111e8 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
HERE = Path(__file__).resolve().parent
DURABLE = Path(_ptp_config.value('input_4b9b378934'))

def main():
    result = json.loads((HERE / 'reports/final_release_verification.json').read_text('utf-8'))
    assert result['status'] == 'STATIC_RELEASE_PASS' and result['runtime_tested'] is False
    archive = Path(result['archive'])
    with archive.open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == result['sha256']
    evidence = DURABLE / '交付证据_v1.1.0_20261206'
    evidence.mkdir(exist_ok=False)
    names = ('final_release_verification.json', 'release_package.json', 'coverage_classification.json', 'native_layout_proof.json', 'native_frame_definitions.json', 'script_geometry_modes.json', 'native_font_lookup_proof.json', 'layout_plan_proof.json', 'table_layout_proof.json', 'tables_native_proof.json', 'container_release_proof.json', 'script_rebuild_proof.json', 'wording_freeze_manifest.json', 'prior_accepted_release_baseline.json')
    for name in names:
        shutil.copy2(HERE / 'reports' / name, evidence / name)
    for source, name in ((HERE / 'font_ready/proof.json', 'font_bake_proof.json'), (HERE / 'source_verification.json', 'source_verification_intake.json'), (HERE / 'FONT_APPROVAL_USER_RECORD.json', 'FONT_APPROVAL_USER_RECORD.json')):
        shutil.copy2(source, evidence / name)
    for name in ('wording_frozen.jsonl', 'layout_frozen.jsonl', 'script_field_readback.jsonl', 'table_translations_authored.json', 'table_layout_frozen.json'):
        shutil.copy2(HERE / 'reports' / name, evidence / name)
    tools = evidence / '构建核验说明与脚本'
    tools.mkdir()
    for name in ('plan_script_layout.py', 'plan_table_layout.py', 'rebuild_scripts.py', 'rebuild_tables_and_native.py', 'rebuild_containers.py', 'build_approved_fonts.py', 'verify_native_fonts.py', 'verify_release.py', 'package_release.py', 'capture_native_frames.py', 'audit_geometry_commands.py', 'native_context.py'):
        shutil.copy2(HERE / name, tools / name)
    for name in ('patch_manifest.json', '使用说明.txt', 'FONT_SOURCES.json'):
        shutil.copy2(HERE / 'release_documents' / name, evidence / name)
    sidecar = archive.with_name(archive.name + '.sha256.txt')
    assert not sidecar.exists()
    sidecar.write_text(result['sha256'] + '  ' + archive.name + '\n', 'utf-8')
    report = f"{_ptp_config.value('text_data_4dc286bbb9')}{archive}`\n- 大小：{result['bytes']:,} 字节（约 {result['bytes'] / 1000000000:.2f} GB）。\n- SHA-256：`{result['sha256']}{_ptp_config.value('text_data_c8866dd98d')}"
    report_path = DURABLE / 'v1.1.0_完工报告_20261206.md'
    assert not report_path.exists()
    report_path.write_text(report, 'utf-8')
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f"\n- {stamp} 《戦場の円舞曲 NS》v1.1.0补丁已生成并通过最终ZIP独立回读、CPK/脚本/字库/IPS及手动安装移除恢复校验；成品：{archive}；SHA256：{result['sha256']}。旧v1.0.0成品保留。runtime_tested:false，等待用户运行验收。\n"
    for path in (HERE / '进度.md', Path(_ptp_config.value('input_6bb03ce6b0'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)
    state = json.loads((HERE / 'progress-state.json').read_text('utf-8-sig'))
    state.update(stop=True, phase='v1.1.0补丁打包及最终独立校验完成，已交付，等待用户运行验收')
    (HERE / 'progress-state.json').write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(json.dumps({'archive': str(archive), 'report': str(report_path), 'evidence': str(evidence), 'sha256': result['sha256']}, ensure_ascii=False))
if __name__ == '__main__':
    main()
