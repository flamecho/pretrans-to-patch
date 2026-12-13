"""Seal readback evidence and copy only a verified new version to formal NS output."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime
import json, shutil, sys, zipfile
from pathlib import Path
from continue_intake import W, PREFIX, TITLE_ID, TZ, save, sha, file_sha, progress
sys.path.insert(0, _ptp_config.value('input_870e7ee5ac'))
from verify_patch_zip import verify

def load(name):
    return json.loads((W / name).read_text('utf8'))

def main():
    verified = load('release_verification.json')
    assert verified['status'] == 'PASS'
    package = load('candidate_package.json')
    path = Path(package['path'])
    assert file_sha(path) == package['sha256'] == verified['package']['sha256']
    generic = verify(path, 'manifest.json', [])
    save(W / 'generic_sealed_zip_verification.json', generic)
    with zipfile.ZipFile(path) as z:
        fades = []
        for line in (W / 'extraction_audit/sources.jsonl').read_text('utf8').splitlines():
            r = json.loads(line)
            if r['kind'] != 'title fade without new text':
                continue
            member = 'Data/StreamingAssets/snr/' + r['source']
            cells = [s.split(',') for s in z.read(PREFIX + member).decode('utf-8-sig').splitlines()]
            i = r['row'] - 1
            assert cells[i][12:14] == cells[i - 1][12:14], r
            fades.append([member, r['row']])
        assert len(fades) == 153
        save(W / 'sealed_title_fade_verification.json', dict(status='PASS', synchronized_copies=len(fades), click_boundaries_unchanged=True))
        readme = z.read('使用说明.txt')
        manifest = z.read('manifest.json')
    checks = []
    for r in load('source_inputs.json'):
        p = Path(r['path'])
        digest = file_sha(p)
        assert digest == r['sha256'] and p.stat().st_size == r['bytes'], p
        checks.append(dict(path=str(p), sha256=digest, unchanged=True))
    save(W / 'final_source_preservation.json', checks)
    progress('封包独立静态核验、五脸2866字符非空渲染和153处标题淡出同步通过；源NSP、译库和旧补丁完整SHA256未变，开始复制新成品。')
    target_dir = Path(_ptp_config.value('input_7bb45a5a13'))
    assert target_dir.is_dir()
    target = target_dir / path.name
    pending = target.with_suffix('.zip.partial')
    assert not target.exists() and (not pending.exists())
    shutil.copyfile(path, pending)
    assert file_sha(pending) == package['sha256'] and pending.stat().st_size == package['bytes']
    pending.rename(target)
    assert file_sha(target) == package['sha256']
    script = load('sealed_script_verification.json')
    layout = load('sealed_glyph_and_layout_verification.json')
    choice = load('sealed_choice_layout_verification.json')
    font = load('sealed_embedded_font_verification.json')
    wrap = load('wrap_review_decisions.json')
    extract = load('extraction_audit/summary.json')
    stamp = datetime.now(TZ).isoformat(timespec='seconds')
    out = path.parent
    report = f"# 《魔界王子と魅惑のナイトメア ～誘惑の口づけ～》简体中文补译与排版报告\n\n交付时间：{stamp}。补丁v1.1.0，用户批准字体A。静态检查通过；没有启动游戏、Eden或实机，`runtime_tested:false`。Eden安装状态另见安装回执。\n\n## 成品\n\n- 正式ZIP：`{target}`\n- 工作区副本：`{path}`\n- 文件大小：{package['bytes']:,}字节（{package['bytes'] / 1048576:.1f}MiB）。\n- SHA256：`{package['sha256']}`\n- 适用Nintendo Switch日文游戏**1.0.3**，Title ID `{TITLE_ID}{_ptp_config.value('text_data_999edd2dcc')}{script['changed_wrap_fields']}。\n- 显式行数分布：{layout['page_row_counts']}。\n- 最大行宽：{layout['max_line_width']:.3f}/800；超宽0、禁则行首0。\n- 保守高度：{layout['max_body_conservative_height']}，分别满足原正文/旁白高度。\n- 450选项最大宽：{choice['max_width']:.3f}{_ptp_config.value('text_data_1f75969e16')}{font['bundles_checked']}{_ptp_config.value('text_data_0968bb5b58')}"
    report_path = out / '汉化补丁完成报告_v1.1.0_A.md'
    assert not report_path.exists()
    report_path.write_text(report, 'utf8')
    instructions = out / '安装说明_v1.1.0_A.txt'
    instructions.write_bytes(readme)
    manifest_path = out / '补丁文件清单_v1.1.0_A.json'
    manifest_path.write_bytes(manifest)
    for source, suffix in [(report_path, '_完成报告.md'), (instructions, '_安装说明.txt'), (manifest_path, '_文件清单.json')]:
        dest = target_dir / (path.stem + suffix)
        assert not dest.exists()
        shutil.copyfile(source, dest)
    durable = Path(_ptp_config.value('input_efdc1cf97f'))
    assert not durable.exists()
    durable.mkdir()
    for p in W.glob('*.json'):
        shutil.copyfile(p, durable / p.name)
    for name in ['reviewed_text_frozen.jsonl', 'wrapped_text_final.jsonl', 'wrapped_text_release.jsonl', 'native_text_and_defaults_trace.txt', 'focused_consumer_trace.txt', 'native_layout_trace.txt']:
        shutil.copyfile(W / name, durable / name)
    for p in [report_path, out / '正文十字字体对比_A宋体_B黑体_r2.png', out / '成品双字体静态排版抽查.png']:
        shutil.copyfile(p, durable / p.name)
    scripts = durable / '制作脚本'
    scripts.mkdir()
    for p in W.glob('*.py'):
        shutil.copyfile(p, scripts / p.name)
    extraction = durable / 'extraction_audit'
    extraction.mkdir()
    for p in (W / 'extraction_audit').glob('*'):
        if p.is_file():
            shutil.copyfile(p, extraction / p.name)
    receipt = dict(status='DELIVERED_STATIC_VERIFIED', delivered_at=stamp, patch=str(target), workspace_copy=str(path), bytes=package['bytes'], sha256=package['sha256'], target_readback_sha256=file_sha(target), source_inputs_preserved=True, old_patch_preserved=True, runtime_tested=False, cleanup_performed=False, report=str(report_path), installation_instructions=str(instructions), durable_audit=str(durable))
    save(out / '交付核验_v1.1.0_A.json', receipt)
    save(durable / '交付核验_v1.1.0_A.json', receipt)
    state = load('project_state.json')
    state.update(phase='delivered_static_verified_awaiting_eden_install', formal_patch_built=True, updated_at=stamp, font_confirmation_pending=False, remaining=['Eden installation and file readback'], runtime_tested=False, final_patch=str(target), final_patch_sha256=package['sha256'], durable_audit=str(durable), cleanup_performed=False)
    save(W / 'project_state.json', state)
    save(durable / 'project_state.json', state)
    progress(f"正式v1.1.0 A已交付指定NS目录，复制后SHA256一致：{package['sha256']}。静态检查通过，接下来安装Eden；原版及旧成品保持。")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
