"""Final archive readback, isolated copy/restore proof and durable delivery report."""
import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import sys
import json
import shutil
import hashlib
import zipfile
import subprocess
import importlib.util
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from package_release import sha, REPORT, STAGE
from progress import log
if __name__ == '__main__':
    record = json.loads((WORK / 'release_record.json').read_text('utf-8'))
    release = Path(record['path'])
    assert sha(release) == record['sha256']
    verifier = Path(_ptp_config.value('input_124601f9bf'))
    spec = importlib.util.spec_from_file_location('zip_verifier', verifier)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    generic = module.verify(str(release), 'SHA256SUMS.txt', [''])
    folder = WORK / 'final_zip_readback'
    folder.mkdir(exist_ok=False)
    with zipfile.ZipFile(release) as archive:
        names = archive.namelist()
        assert not any((n.endswith(('.exe', '.dll', '.bat', '.cmd', '.ps1', '.nsp', '.xci', '.xcz', '.nca')) for n in names))
        runtime = [n for n in names if n.startswith('atmosphere/')]
        assert len(runtime) == 9
        for entry in archive.infolist():
            target = folder.joinpath(*entry.filename.split('/'))
            assert target.resolve().is_relative_to(folder.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(entry))
    manifest = json.loads((folder / 'patch_manifest.json').read_text('utf-8'))
    preflight = json.loads((WORK / 'prepackage_verification.json').read_text('utf-8'))
    assert {r['path'] for r in manifest['payloads']} == set(runtime)
    for row in manifest['payloads']:
        path = folder / row['path']
        assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256']
        assert preflight['payload_hashes'][row['path']] == row['sha256']
    print('ZIP HASH, CRC, PATH AND MANIFEST CHECKS PASSED', generic, flush=True)
    root = folder / 'atmosphere/contents/010024F024250000/romfs'
    ips, = (folder / 'atmosphere/exefs_patches').rglob('*.ips')
    final_proof = WORK / 'final_zip_verification.json'
    subprocess.run([sys.executable, str(WORK / 'verify_release.py'), '--root', str(root), '--ips', str(ips), '--out', str(final_proof)], check=True)
    verification = json.loads(final_proof.read_text('utf-8'))
    for key in ('text', 'fonts', 'native', 'layout', 'required_characters'):
        assert verification[key] == preflight[key], ('package divergence', key)
    sandbox = WORK / 'overlay_simulation'
    sandbox.mkdir(exist_ok=False)
    for row in manifest['payloads']:
        name = row['path']
        target = sandbox / name
        if '/romfs/' in name:
            relative = name.split('/romfs/', 1)[1]
            original = WORK / 'resources' / relative
            assert sha(original) == next((r['sha256'] for r in manifest['supported_originals'] if r['path'] == relative))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, target)
            backup = sandbox / 'backup' / relative
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, backup)
        else:
            assert not target.exists()
            target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(folder / name, target)
        assert sha(target) == row['sha256']
    restored = 0
    for row in manifest['payloads']:
        if '/romfs/' in row['path']:
            relative = row['path'].split('/romfs/', 1)[1]
            target = sandbox / row['path']
            shutil.copy2(sandbox / 'backup' / relative, target)
            assert sha(target) == sha(WORK / 'resources' / relative)
            restored += 1
        else:
            target = sandbox / row['path']
            evidence = sandbox / 'removed_delta' / target.name
            evidence.parent.mkdir(exist_ok=True)
            target.rename(evidence)
    assert restored == 8
    intake = json.loads((WORK / 'intake.json').read_text('utf-8'))
    assert sha(Path(intake['baseline_zip'])) == intake['baseline_zip_sha256']
    record.update({'verification_status': 'static_verified_runtime_pending', 'runtime_tested': False, 'zip_verification': generic, 'isolated_overlay_install_and_restore': True, 'original_romfs_restored_in_scratch': restored, 'baseline_release_unchanged': True})
    (WORK / 'release_record.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    REPORT.mkdir(exist_ok=True)
    evidence = REPORT / '最终验证'
    evidence.mkdir(exist_ok=True)
    for source in (final_proof, WORK / 'release_record.json', WORK / 'font_approval.json', WORK / 'source_identity.json', WORK / 'scripts_ready/proof.json', WORK / 'scripts_ready/wording_corrections.json', WORK / 'native_ready/proof.json', WORK / 'native_ready/sampler_proof.json', WORK / 'layout_overrides.json', WORK / 'native_ready/residual_native_review.json'):
        label = source.name
        if label == 'proof.json':
            label = source.parent.name + '_proof.json'
        shutil.copy2(source, evidence / label)
    shutil.copy2(folder / 'patch_manifest.json', evidence / 'patch_manifest.json')
    shutil.copy2(folder / 'SHA256SUMS.txt', evidence / 'SHA256SUMS.txt')
    shutil.copy2(folder / '安装与说明.txt', REPORT / '安装与说明_v1.1.0.txt')
    audit_sources = ['finalize_scripts.py', 'review_layout.py', 'layout_overrides.json', 'verify_release.py', 'build_full_fonts.py', 'fill_font_gaps.py', 'normalize_font_metrics.py', 'build_font_preview.py', 'finalize_native.py', 'native_supplements.py', 'ruby_supplements.py', 'extend_native_sampler.py', 'package_release.py', 'finish_release.py', 'coverage_preflight.py', 'progress.py', 'scripts_ready/frozen_wording.json', 'scripts_ready/wording_corrections.json', 'scripts_ready/page_layout_audit.json', 'scripts_ready/proof.json', 'fonts_ready/proof.json', 'prepackage_verification.json', 'final_zip_verification.json', 'release_record.json', 'font_approval.json', 'final_required_chars.txt', 'intake.json', 'source_identity.json', 'translation_audit.json', 'text_audit/native_exclusions.json', 'native_ready/proof.json', 'native_ready/sampler_proof.json', 'native_ready/residual_native_review.json', 'layout_values.txt', 'message_mode_consumer.txt', 'name_entry_dimensions.txt', 'font_info_load_disasm.txt', 'font_glyph_draw_disasm.txt', 'draw_path2.txt', '进度.md', 'font_preview_v2/font_preview_manifest.json']
    audit = REPORT / '本次构建与排版审计_v1.1.0.zip'
    assert not audit.exists()
    with zipfile.ZipFile(audit, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name in audit_sources:
            path = WORK / name
            if path.exists():
                archive.write(path, name)
        for name in ('audit_yamiiro.py', 'yamiiro_repack_proof.py', 'yamiiro_address_audit.py', 'yamiiro_cz_font.py', 'a64_refs.py', 'build_yamiiro_native_ui.py', 'yamiiro_cz_codec.c'):
            archive.write(WORK.parent / 'tools' / name, 'tools/' + name)
    result = verification
    report = f"{_ptp_config.value('text_data_12708d899d')}{release}`\n- 大小：{record['bytes']:,} 字节（{record['bytes'] / 1024 ** 2:.2f} MiB）。\n- SHA-256：`{record['sha256']}`\n- Title ID：`{manifest['title_id']}`\n- Build ID：`{manifest['build_id']}`\n- 原版 main SHA-256：`{manifest['supported_main_sha256']}`\n- 原有成品保留，其SHA-256仍为 `{intake['baseline_zip_sha256']}{_ptp_config.value('text_data_8729656d24')}{result['text']['fields']['message']:,}{_ptp_config.value('text_data_2cfbb6ee94')}{result['fonts']['native_glyph_checks']:,}项实际字形检查通过。\n- 最终使用字符的保守集合为{result['fonts']['required_characters']:,}{_ptp_config.value('text_data_99be541b3c')}{result['layout']['click_pages']:,}个点击页，{result['layout']['measured_rows']:,}{_ptp_config.value('text_data_a9159621cb')}{result['text']['jump_targets']}个跳转、{result['text']['scene_calls']}个场景调用、{result['text']['labels']}个标签按指令身份独立回读。\n- 仍有{result['layout']['short_rows_diagnostic']}{_ptp_config.value('text_data_5e1bf698b7')}{evidence}`\n- 构建/排版审计包：`{audit}`\n- 本次未清理文件，原游戏、译库、旧成品和工作资料均保留，未回收或回滚任何成品。\n"
    (REPORT / '最终交付报告_v1.1.0.md').write_text(report, encoding='utf-8')
    output_record = release.with_suffix('.sha256.txt')
    assert not output_record.exists()
    output_record.write_text(f"{record['sha256']}  {release.name}\n", encoding='utf-8')
    log(f"v1.1.0最终ZIP回读通过；成品{record['bytes']:,}字节，SHA-256={record['sha256']}。静态完成、未运行游戏；原成品与全部资料保留。")
    print('FINAL DELIVERY', json.dumps(record, ensure_ascii=False, indent=2), flush=True)
