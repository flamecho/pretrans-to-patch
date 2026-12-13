"""Keep compact reproducibility and acceptance evidence before OS recycling."""
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
import gzip
import hashlib
import importlib.metadata
import json
import shutil
import sys
import zipfile
WORK = Path(__file__).resolve().parent
DEST = Path(_ptp_config.value('input_e4faedbf27'))
TOOLS = Path(_ptp_config.value('input_9fac32fd27'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(name):
    return json.loads((WORK / name).read_text(encoding='utf-8'))

def main():
    final = load('final_verification.json')
    release = load('release_record.json')
    assert final['status'] == 'PASS'
    patch = Path(final['archive'])
    assert sha(patch.read_bytes()) == final['sha256']
    DEST.mkdir(parents=True, exist_ok=True)
    assert not (DEST / '归档清单.json').exists()
    compact = ['source_identity.json', 'existing_patch_inventory.json', 'alignment.json', 'wording_freeze.json', 'required_characters.json', 'reviewed_script_overrides.json', 'reviewed_gbnl_translations.json', 'reviewed_native_translations.json', 'reviewed_translation_overrides.json', 'translation_provenance.json', 'font_online_sources.json', 'font_comparison_v2.json', 'font_build_report.json', 'layout_plan.json', 'styled_wrap_calibration.json', 'extended_cry_review.json', 'native_layout_verification.json', 'native_layout_failures.json', 'short_final_rows.json', 'short_final_rows_review.json', 'ui_native_metrics.json', 'baseline_audit_summary.json', 'baseline_source_proofs.json', 'revision_script_proofs.json', 'revision_table_proofs.json', 'revision_cpk_proofs.json', 'release_record.json', 'final_verification.json', 'progress.md', 'resources_build_final.log', 'layout_verify_final.log', 'ui_metrics_final.log', 'package_build_final.log', 'package_verify_final.log']
    evidence = DEST / '复核证据.zip'
    manifest = []
    with zipfile.ZipFile(evidence, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in compact:
            p = WORK / name
            assert p.is_file(), name
            data = p.read_bytes()
            z.writestr(name, data)
            manifest.append({'member': name, 'sha256': sha(data), 'bytes': len(data)})
        for p in sorted((WORK / 'fonts').glob('*.json')):
            data = p.read_bytes()
            name = 'font_parameters/' + p.name
            z.writestr(name, data)
            manifest.append({'member': name, 'sha256': sha(data), 'bytes': len(data)})
        for p in sorted((WORK / 'font_preview_records').glob('*.bin')):
            data = p.read_bytes()
            name = 'font_preview_records/' + p.name
            z.writestr(name, data)
            manifest.append({'member': name, 'sha256': sha(data), 'bytes': len(data)})
    with zipfile.ZipFile(evidence) as z:
        assert z.testzip() is None
        for item in manifest:
            assert sha(z.read(item['member'])) == item['sha256']
    for name in ('layout_fields.jsonl', 'phrase_boundary_review.json', 'soft_wrap_changes.json'):
        p = WORK / name
        target = DEST / (name + '.gz')
        with p.open('rb') as source, target.open('xb') as raw:
            with gzip.GzipFile(filename='', fileobj=raw, mode='wb', mtime=0) as gz:
                shutil.copyfileobj(source, gz)
        with gzip.open(target, 'rb') as gz:
            assert sha(gz.read()) == sha(p.read_bytes())
        manifest.append({'file': target.name, 'uncompressed_sha256': sha(p.read_bytes()), 'sha256': sha(target.read_bytes()), 'bytes': target.stat().st_size})
    snapshots = DEST / '构建源码快照.zip'
    dependencies = ['ghp_native_renderer.py', 'ghp_font_repair.py', 'ghp_menu_labels.py', 'bws_gbnl.py', 'bws_ffu_font.py', 'build_bws_patch.py']
    sources = [(p, 'title/' + p.name) for p in sorted(WORK.glob('*.py'))]
    sources += [(TOOLS / name, 'local_dependencies/' + name) for name in dependencies]
    shared = Path(_ptp_config.value('input_fecbb6caa9'))
    sources += [(shared / name, 'shared_helpers/' + name) for name in ('gbnl64_footer.py', 'indexed_uf_raster.py')]
    typed = TOOLS / 'stcm_typed_rewrite.py'
    sources.append((typed, 'local_dependencies/' + typed.name))
    with zipfile.ZipFile(snapshots, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p, name in sources:
            assert p.is_file(), p
            data = p.read_bytes()
            z.writestr(name, data)
            manifest.append({'source': str(p), 'member': name, 'sha256': sha(data), 'bytes': len(data)})
    with zipfile.ZipFile(snapshots) as z:
        assert z.testzip() is None
        for p, name in sources:
            assert z.read(name) == p.read_bytes()
    for name in ('advfont_font_comparison_v2.png', 'sysfont_font_comparison_v2.png', 'continuous_font_preview_v2.png'):
        shutil.copy2(WORK / name, DEST / name)
        assert (DEST / name).read_bytes() == (WORK / name).read_bytes()
    versions = {}
    for package in ('Pillow', 'numpy', 'fonttools', 'jieba', 'unicorn', 'capstone', 'nsz'):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = 'not-installed'
    summary = release['summary']
    counts = final['counts']
    layout = summary['layout_plan']['counts']
    report = f"{_ptp_config.value('text_data_829973c346')}{patch}`\n- 大小：{final['bytes']:,} 字节。\n- SHA-256：`{final['sha256']}`。\n- 适用：Nintendo Switch，Title ID `{summary['title_id']}`，Application CNMT version 0 / v1.0.0。\n- Build ID：`{summary['build_id']}`。\n- 手动复制 Atmosphère 补丁，只有3个CPK和1个精确Build ID的IPS作为运行载荷；没有完整游戏、NSO或密钥。\n- 旧发布包保持原样，SHA-256 `{summary['baseline_zip_sha256']}{_ptp_config.value('input_7cf72ff983')}{layout['evaluated_pages']:,}页，调整{layout['reflowed_pages']:,}页，最终显式软换行{layout['inserted_soft_breaks']:,}处；超过15字作为评估触发条件，按实际宽度及语义决定断点。\n- 对{counts['frozen_fields_checked']:,}个冻结字段验证删除软换行后的正文完全相同；宏、控制码、分支和点击/翻页边界保留。\n- 原生隔离CPU消费者：正文{summary['native_layout']['counts']['body']:,}例、回看{summary['native_layout']['counts']['log']:,}例、全屏{summary['native_layout']['counts']['novel']:,}{_ptp_config.value('text_data_c1ce85fe3a')}{counts['scripts_inverse_verified']}个实际修改脚本通过有类型引用逆向复原，6张表检查活动指针，2份字库通过原生查字，{counts['unchanged_packed_members']}{_ptp_config.value('text_data_27f1a8e813')}{WORK}{_ptp_config.value('text_data_c874f06cb9')}"
    (DEST / '交付报告.md').write_text(report, encoding='utf-8', newline='\n')
    archive_record = {'runtime_tested': False, 'patch': final, 'python': sys.version, 'dependencies': versions, 'files': manifest, 'evidence_zip_sha256': sha(evidence.read_bytes()), 'source_snapshot_zip_sha256': sha(snapshots.read_bytes())}
    (DEST / '归档清单.json').write_text(json.dumps(archive_record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(DEST / '交付报告.md'), 'archive': str(DEST), 'retained_records': len(manifest), 'patch_sha256': final['sha256']}, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
