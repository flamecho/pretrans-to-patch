"""Full-corpus raster/source closure, durable audit, and verified formal delivery."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_acd9fb83ee as _ptp_config
from datetime import datetime
from io import BytesIO
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
from continue_intake import W, PREFIX, TZ, save, sha, progress, file_sha
import UnityPy
import freetype
sys.path.insert(0, _ptp_config.value('input_4daec907c4'))
from verify_patch_zip import verify

def main():
    verified = json.loads((W / 'release_verification.json').read_text('utf8'))
    assert verified['status'] == 'PASS'
    pkg = json.loads((W / 'candidate_package.json').read_text('utf8'))
    assert pkg['packaging_revision'] == 3
    path = Path(pkg['path'])
    assert file_sha(path) == pkg['sha256'] == verified['package']['sha256']
    out = path.parent
    save(W / 'generic_sealed_zip_verification.json', verify(path, 'manifest.json', []))
    required = json.loads((W / 'full_visible_corpus_coverage.json').read_text('utf8'))['required']
    with zipfile.ZipFile(path) as z:
        env = UnityPy.load(z.read(PREFIX + 'Data/StreamingAssets/prefab/charasel.jp'))
        raster = []
        for obj in env.objects:
            if obj.type.name != 'Font':
                continue
            tree = obj.read_typetree()
            data = bytes(tree['m_FontData'])
            face = freetype.Face(BytesIO(data))
            face.set_pixel_sizes(0, 32)
            for c in required:
                assert face.get_char_index(ord(c)), (tree['m_Name'], c)
                face.load_char(c, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_AUTOHINT)
                assert any(face.glyph.bitmap.buffer), (tree['m_Name'], c, 'empty rendered glyph')
            raster.append(dict(name=tree['m_Name'], sha256=sha(data), characters=len(required), nonblank_rasters=True))
        assert len(raster) == 4
        save(W / 'sealed_full_corpus_raster_verification.json', dict(status='PASS', faces=raster, runtime_tested=False))
        fades = []
        for line in (W / 'extraction_audit/sources.jsonl').read_text('utf8').splitlines():
            r = json.loads(line)
            if r['kind'] != 'title fade without new text':
                continue
            member = 'Data/StreamingAssets/snr/' + r['source']
            rows = [x.split(',') for x in z.read(PREFIX + member).decode('utf-8-sig').splitlines()]
            i = r['row'] - 1
            assert rows[i][12:14] == rows[i - 1][12:14], r
            fades.append([member, r['row']])
        assert len(fades) == 180
        save(W / 'sealed_title_fade_verification.json', dict(status='PASS', synchronized_copies=180, click_boundaries_unchanged=True))
        instructions = z.read('使用说明.txt')
        manifest = z.read('manifest.json')
    inputs = json.loads((W / 'source_inputs.json').read_text('utf8'))
    checks = []
    for r in inputs:
        p = Path(r['path'])
        digest = file_sha(p)
        assert digest == r['sha256'] and p.stat().st_size == r['bytes'], p
        checks.append(dict(path=str(p), sha256=digest, unchanged=True))
    save(W / 'final_source_preservation.json', checks)
    progress('最终3003字符逐脸非空像素检查、180处标题淡出同步和通用ZIP校验通过；原NSP、原RAR、旧补丁及译库完整SHA256未变。开始复制正式成品。')
    target_dir = Path(_ptp_config.value('input_3077b7b467'))
    assert target_dir.is_dir()
    target = target_dir / path.name
    assert not target.exists()
    pending = target.with_suffix('.zip.partial')
    assert not pending.exists()
    shutil.copyfile(path, pending)
    assert file_sha(pending) == pkg['sha256'] and pending.stat().st_size == pkg['bytes']
    pending.rename(target)
    assert file_sha(target) == pkg['sha256']
    script = json.loads((W / 'sealed_script_verification.json').read_text('utf8'))
    layout = json.loads((W / 'sealed_glyph_and_layout_verification.json').read_text('utf8'))
    choice = json.loads((W / 'sealed_choice_layout_verification.json').read_text('utf8'))
    stamp = datetime.now(TZ).isoformat(timespec='seconds')
    report = f"# 《魔界王子と魅惑のナイトメア ～魔性の口づけ～》简体中文补译与排版报告\n\n交付时间：{stamp}{_ptp_config.value('text_data_05aeea3f62')}{target}`\n- 工作区副本：`{path}`\n- 大小：{pkg['bytes']:,} 字节（{pkg['bytes'] / 1048576:.1f} MiB）。\n- SHA-256：`{pkg['sha256']}{_ptp_config.value('input_d600313f8d')}{layout['page_row_counts']}；最大3行。\n- 默认及9/9/10字姓名压力下，正文/回看最大行宽{layout['max_line_width']:.3f}/800；超宽0，禁则行首0。\n- 最大保守文字高度{layout['max_body_conservative_height']:.4f}，小于原正文框150；原旁白框620。\n- 450条选项最大宽{choice['max_width']:.3f}{_ptp_config.value('text_data_721b964466')}"
    report_path = out / '汉化补丁完成报告_v1.1.0_r3.md'
    assert not report_path.exists()
    report_path.write_text(report, 'utf8')
    install_path = out / '安装说明_v1.1.0_r3.txt'
    install_path.write_bytes(instructions)
    (out / '补丁文件清单_v1.1.0_r3.json').write_bytes(manifest)
    for source, suffix in [(report_path, '_完成报告.md'), (install_path, '_安装说明.txt'), (out / '补丁文件清单_v1.1.0_r3.json', '_文件清单.json')]:
        dest = target_dir / (path.stem + suffix)
        assert not dest.exists()
        shutil.copyfile(source, dest)
    durable = Path(_ptp_config.value('input_11499f4bc8'))
    assert not durable.exists()
    durable.mkdir()
    for p in W.glob('*.json'):
        shutil.copyfile(p, durable / p.name)
    for name in ['reviewed_text_frozen.jsonl', 'wrapped_text_release.jsonl', 'wrapped_text_revision3.jsonl']:
        shutil.copyfile(W / name, durable / name)
    scripts = durable / '制作脚本'
    scripts.mkdir()
    for p in W.glob('*.py'):
        shutil.copyfile(p, scripts / p.name)
    for name in ['native_text_and_defaults_trace.txt', 'native_keyboard_limit_trace.txt', 'focused_consumer_trace.txt']:
        shutil.copyfile(W / name, durable / name)
    for p in [report_path, out / '成品静态排版抽查.png', out / '字体同方案十字核对.png']:
        shutil.copyfile(p, durable / p.name)
    receipt = dict(status='DELIVERED_STATIC_VERIFIED', delivered_at=stamp, patch=str(target), workspace_copy=str(path), bytes=pkg['bytes'], sha256=pkg['sha256'], target_readback_sha256=file_sha(target), source_inputs_preserved=True, old_patch_preserved=True, runtime_tested=False, cleanup_performed=False, report=str(report_path), installation_instructions=str(install_path), durable_audit=str(durable))
    save(out / '交付核验_v1.1.0_r3.json', receipt)
    save(durable / '交付核验_v1.1.0_r3.json', receipt)
    state = json.loads((W / 'project_state.json').read_text('utf8'))
    state.update(phase='delivered_static_verified_awaiting_eden_install', formal_patch_built=True, updated_at=stamp, font_confirmation_pending=False, remaining=['Eden installation and readback'], runtime_tested=False, final_patch=str(target), final_patch_sha256=pkg['sha256'], durable_audit=str(durable), cleanup_performed=False)
    save(W / 'project_state.json', state)
    progress(f"正式v1.1.0 r3已交付NS目录，复制后SHA256一致：{pkg['sha256']}。所有静态检查通过，准备安装到Eden；没有启动游戏或清理资料。")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
