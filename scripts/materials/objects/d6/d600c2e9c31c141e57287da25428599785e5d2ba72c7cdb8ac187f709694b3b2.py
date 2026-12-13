"""Record delivery only after both independent package readers succeed."""
import _ptp_source_config_c2377310ae as _ptp_config
from datetime import datetime, timezone, timedelta
import shutil
import zipfile
from project import *

def main():
    candidate = json.loads((WORK / 'release_candidate.json').read_text('utf8'))
    archive = Path(candidate['archive'])
    resource = json.loads((WORK / 'release_resource_readback.json').read_text('utf8'))
    managed = json.loads((WORK / 'packaged_managed_readback.json').read_text('utf-8-sig'))
    native = json.loads((WORK / 'script_native_page_audit.json').read_text('utf8'))
    body = json.loads((WORK / 'body_layout_independent_audit.json').read_text('utf8'))
    digest = sha(archive)
    assert digest == candidate['sha256'] == resource['sha256']
    assert archive.stat().st_size == candidate['bytes'] == resource['bytes']
    assert resource['status'] == resource['zip']['status'] == 'PASS'
    assert resource['manual_overlay_and_removal_simulation'] == 'PASS'
    assert not resource['missing_glyphs']
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read('manifest.json'))
        dll = next((f for f in manifest['files'] if f['path'].endswith('/Assembly-CSharp.dll')))
        instructions = z.read('安装说明.txt')
    assert managed['output_sha256'] == dll['sha256']
    assert managed['plan_sha256'] == manifest['build_inputs']['managed_layout_plan_sha256']
    assert managed['scoped_fields_verified'] == 2578
    assert managed['default_name_initializers'] == 4
    for key in ('resources_unchanged', 'original_metadata_tokens_preserved', 'external_dependencies_unchanged', 'branches_and_exception_regions_checked'):
        assert managed[key] is True, key
    assert native['source_script_build_ledger_sha256'] == manifest['build_inputs']['script_build_ledger_sha256']
    assert native['script_layout_plan_sha256'] == manifest['build_inputs']['script_layout_plan_sha256']
    assert native['overflow'] == native['physical_width_issues'] == native['screen_height_issues'] == 0
    assert not body['issues'] and body['risk_counts'].get('leading_closing', 0) == 0
    assert managed['runtime_tested'] is resource['runtime_tested'] is manifest['runtime_tested'] is False
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    report = {'status': 'STATIC_VERIFIED_DELIVERED', 'completed_at': stamp, 'package': str(archive), 'sha256': digest, 'bytes': archive.stat().st_size, 'title_id': manifest['title_id'], 'source_app_ver': manifest['source_app_ver'], 'source_sfo_version': manifest['source_sfo_version'], 'runtime_tested': False, 'script_files': resource['script_files'], 'script_display_fields': resource['script_fields_verified'], 'managed_display_fields': managed['scoped_fields_verified'], 'body_records': body['planned'], 'native_pages': native['pages'], 'native_width_overflow': 0, 'native_height_overflow': 0, 'native_row_overflow': 0, 'leading_closing_punctuation': 0, 'native_residual_block_cases': ['1198:157 divider', '1825:153 slash'], 'glyphs_pixelwise_verified': resource['font_glyphs_verified_pixelwise'], 'final_corpus_characters': resource['final_corpus_characters'], 'missing_glyphs': [], 'runtime_files': resource['runtime_files'], 'manual_overlay_and_removal_simulation': 'PASS', 'package_resource_readback': '最终压缩包原生资源独立回读.json', 'package_managed_readback': '最终压缩包托管资源独立回读.json', 'known_limits': ['Static verification only; game, emulator and hardware were not launched.', '4096x4096 font texture device behavior remains untested.', 'Image text excluded by request.', 'Signed Sony system trophies remain Japanese; Chinese reference included.', 'Supplied database declares unproofread machine translation; no full manual line-by-line proofreading claim.'], 'cleanup_performed': False}
    save(DURABLE / '最终交付验收.json', report)
    shutil.copy2(WORK / 'packaged_managed_readback.json', DURABLE / '最终压缩包托管资源独立回读.json')
    text = f"# TOKYO ヤマノテ BOYS for V MAIN DISC 汉化补丁交付验收\n\n完成时间：{stamp}\n\n- 补丁：`{archive}`\n- 大小：{archive.stat().st_size:,} 字节（约 {archive.stat().st_size / 1024 ** 2:.2f} MiB）。\n- SHA-256：`{digest}{_ptp_config.value('text_data_4242eb71f6')}{DURABLE}`。本轮未清理、回滚或覆盖原版、已有成品及历史候选。\n"
    (DURABLE / '最终交付验收.md').write_text(text, encoding='utf8')
    sidecars = {archive.with_suffix('.sha256'): f'{digest}  {archive.name}\n'.encode('utf8'), archive.with_name(archive.stem + '_安装说明.txt'): instructions, archive.with_name(archive.stem + '_验收报告.md'): text.encode('utf8')}
    for path, contents in sidecars.items():
        if path.exists():
            assert path.read_bytes() == contents, f'Existing sidecar differs: {path}'
        else:
            with path.open('xb') as handle:
                handle.write(contents)
    candidate.update({'status': 'static_verified_delivered', 'verified_at': stamp, 'managed_readback': 'PASS', 'resources_readback': 'PASS', 'acceptance_report': str(DURABLE / '最终交付验收.md')})
    save(WORK / 'release_candidate.json', candidate)
    log(f"正式补丁已交付：{archive}；{archive.stat().st_size}字节，SHA256 {digest}{_ptp_config.value('text_data_2c808e7570')}")
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
