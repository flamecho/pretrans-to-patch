"""Produce a versioned manual PSV rePatch overlay; no game installer or executable."""
import _ptp_source_config_c2377310ae as _ptp_config
from datetime import datetime
import shutil
import zipfile
from project import *
TITLE_ID = 'PCSG01048'
VERSION = 'v0.1.0'
RELEASE_NAME = f'TOKYO_YAMANOTE_BOYS_MAIN_PSV_SC_{VERSION}_20261205'
OUTPUT = Path(_ptp_config.value('input_c691f85e96'))

def require_current_checks():
    """Reject stale audits before creating any release directory."""
    read = lambda name: json.loads((WORK / name).read_text('utf8'))
    assert sha(WORK / 'dec/archive.psarc') == '11cb14a00031b1c74bd671f72a4fba7cf836633a1344d9b1f6fe5b95be47eb40'
    assert sha(WORK / 'dec/Media/Managed/Assembly-CSharp.dll') == 'eb9a3ee10ce1caa7a4701508eaa79e94853f9fe2ac981eb4b980a7c716c1b472'
    native = read('script_native_page_audit.json')
    assert native['source_script_build_ledger_sha256'] == sha(WORK / 'script_build_ledger.json')
    assert native['script_layout_plan_sha256'] == sha(WORK / 'script_layout_plan.json')
    for key in ('overflow', 'physical_width_issues', 'screen_height_issues'):
        assert native[key] == 0, (key, native[key])
    assert native['pages'] == 71353
    assert native['residual_block_transitions'] == 2
    body = read('body_layout_independent_audit.json')
    assert body['planned'] == body['expected_body'] == 73812
    assert body['overflow'] == 0 and (not body['issues']) and body['soft_wording_preservation']
    assert body['risk_counts'].get('leading_closing', 0) == 0
    assert body['risk_counts'].get('trailing_opening', 0) == 0
    assert not read('body_semantic_overrides_pending.json')
    assert not read('inline_alignment_pending.json')
    ui = read('managed_layout_independent_audit.json')
    managed = read('managed_final_readback.json')
    assert managed['plan_sha256'] == ui['plan_sha256'] == sha(WORK / 'managed_layout_plan.json')
    assert managed['output_sha256'] == sha(WORK / 'build/Media/Managed/Assembly-CSharp.dll')
    assert ui['width_overflow'] == ui['row_overflow'] == ui['leading_closing_punctuation'] == 0
    for row in read('script_build_ledger.json'):
        assert sha(row['path']) == row['sha256'], row['path_id']
    resource = json.loads((DURABLE / '重建资源与PSARC回读.json').read_text('utf8'))
    assert resource['psarc_sha256'] == sha(WORK / 'build/archive.psarc')
    assert resource['resource_sha256'] == sha(WORK / 'build/Media/resources.assets')
    return {'frozen_script_wording_sha256': sha(WORK / 'script_translation_frozen.json'), 'script_layout_plan_sha256': sha(WORK / 'script_layout_plan.json'), 'script_build_ledger_sha256': sha(WORK / 'script_build_ledger.json'), 'managed_layout_plan_sha256': managed['plan_sha256'], 'font_advance_map_sha256': sha(WORK / 'font_advance_map.json')}
README = _ptp_config.value('text_data_8b25c3cb25')

def main():
    inputs = require_current_checks()
    stage = WORK / 'release' / RELEASE_NAME
    assert not stage.exists(), f'Release already staged: {stage}'
    stage.mkdir(parents=True)
    payload = stage / 'rePatch' / TITLE_ID
    (payload / 'Media/Managed').mkdir(parents=True)
    shutil.copy2(WORK / 'build/archive.psarc', payload / 'archive.psarc')
    shutil.copy2(WORK / 'build/Media/Managed/Assembly-CSharp.dll', payload / 'Media/Managed/Assembly-CSharp.dll')
    (stage / '安装说明.txt').write_text(README, encoding='utf8')
    docs = stage / '文档'
    docs.mkdir()
    reports = ['剧本翻译覆盖.json', '剧情残余日文补译校正.json', '完整字库_独立回读.json', '界面最终排版独立核验.json', '界面最终排版报告.md', '界面补译校正重新冻结.json', '重建资源与PSARC回读.json', '源版本SFO.json', '译库来源说明.txt']
    for name in reports:
        shutil.copy2(DURABLE / name, docs / name)
    for source, target in [('managed_final_readback.json', '托管资源独立回读.json'), ('body_layout_independent_audit.json', '剧情逐段排版核验.json'), ('script_native_page_audit.json', '剧情真实页累计核验.json'), ('nonbody_layout_audit.json', '名札选项邮件标题排版核验.json')]:
        shutil.copy2(WORK / source, docs / target)
    fontdir = FONTS / 'TYB_MAIN_ChillRound_official_20261204'
    shutil.copy2(fontdir / 'v3.200/LICENSE.txt', docs / '寒蝉全圆体许可.txt')
    shutil.copy2(fontdir / 'FONT_PROVENANCE_v3.200.json', docs / '字体来源.json')
    trophy = json.loads((WORK / 'managedui_trophy_translation_plan.json').read_text('utf8'))
    lines = ['# 奖杯中文参考', '', '仅供阅读。运行资源仍使用原版有效签名，本文件不要复制到游戏目录。', '']
    for row in trophy:
        lines.extend([f"- {row['source']}", f"  - {row['target']}"])
    (docs / '奖杯中文参考.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    members = []
    runtime = {'rePatch/PCSG01048/archive.psarc': 'archive.psarc', 'rePatch/PCSG01048/Media/Managed/Assembly-CSharp.dll': 'Media/Managed/Assembly-CSharp.dll'}
    for path in sorted(stage.rglob('*')):
        if not path.is_file():
            continue
        rel = path.relative_to(stage).as_posix()
        item = {'path': rel, 'size': path.stat().st_size, 'sha256': sha(path), 'runtime_payload': rel in runtime}
        if rel in runtime:
            original = WORK / 'dec' / runtime[rel]
            item['supported_original_sha256'] = sha(original)
            item['supported_original_size'] = original.stat().st_size
        members.append(item)
    manifest = {'game': 'TOKYO ヤマノテ BOYS for V MAIN DISC', 'platform': 'PSV', 'title_id': TITLE_ID, 'patch_version': VERSION, 'source_app_ver': '01.00', 'source_sfo_version': '01.01', 'deployment': 'manual_hardware_rePatch_overlay', 'runtime_tested': False, 'runtime_whitelist': sorted(runtime), 'image_text_translated': False, 'signed_system_trophies_translated': False, 'build_inputs': inputs, 'files': members}
    save(stage / 'manifest.json', manifest)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    archive = OUTPUT / f'{RELEASE_NAME}.zip'
    assert not archive.exists(), archive
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                z.write(path, path.relative_to(stage).as_posix())
    save(WORK / 'release_candidate.json', {'archive': str(archive), 'stage': str(stage), 'sha256': sha(archive), 'bytes': archive.stat().st_size, 'runtime_tested': False, 'status': 'awaiting_final_package_readback'})
    print(archive, archive.stat().st_size, sha(archive), flush=True)
if __name__ == '__main__':
    main()
