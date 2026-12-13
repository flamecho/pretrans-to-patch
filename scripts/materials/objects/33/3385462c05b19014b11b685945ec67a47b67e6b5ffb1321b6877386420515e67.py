"""Close final static proof, retain evidence and copy the verified patch to NS output."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime
from io import BytesIO
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from continue_intake import W, PREFIX, ROOT, TZ, save, sha, progress
import UnityPy
import freetype

def file_sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    verified = json.loads((W / 'release_verification.json').read_text('utf8'))
    assert verified['status'] == 'PASS'
    pkg = json.loads((W / 'candidate_package.json').read_text('utf8'))
    assert pkg['packaging_revision'] == 3
    path = Path(pkg['path'])
    assert file_sha(path) == pkg['sha256'] and verified['package']['sha256'] == pkg['sha256']
    out = path.parent
    with zipfile.ZipFile(path) as z:
        member = PREFIX + 'Data/StreamingAssets/prefab/charasel.jp'
        env = UnityPy.load(z.read(member))
        required = json.loads((W / 'final_required_characters.json').read_text('utf8'))['required']
        raster = []
        for obj in env.objects:
            if obj.type.name != 'Font':
                continue
            tree = obj.read_typetree()
            data = bytes(tree['m_FontData'])
            face = freetype.Face(BytesIO(data))
            face.set_pixel_sizes(0, 32)
            missing = []
            for c in required:
                assert face.get_char_index(ord(c)), (tree['m_Name'], c)
                face.load_char(c, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_AUTOHINT)
                if not any(face.glyph.bitmap.buffer):
                    missing.append(c)
            assert not missing, (tree['m_Name'], missing)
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
        assert len(fades) == 165
        save(W / 'sealed_title_fade_verification.json', dict(status='PASS', synchronized_copies=165, click_boundaries_unchanged=True))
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
    progress('最终3878字符逐脸非空像素回读及165处标题淡出副本检查通过；原NSP、旧版ZIP及译库完整SHA256未变。开始交付复制。')
    target_dir = Path(_ptp_config.value('input_6158025e1a'))
    assert target_dir.is_dir()
    target = target_dir / path.name
    assert not target.exists(), 'Do not overwrite a prior release.'
    pending = target.with_suffix('.zip.partial')
    assert not pending.exists()
    shutil.copyfile(path, pending)
    assert file_sha(pending) == pkg['sha256'] and pending.stat().st_size == pkg['bytes']
    pending.rename(target)
    assert file_sha(target) == pkg['sha256']
    script = json.loads((W / 'sealed_script_verification.json').read_text('utf8'))
    layout = json.loads((W / 'sealed_glyph_and_layout_verification.json').read_text('utf8'))
    choice = json.loads((W / 'sealed_choice_layout_verification.json').read_text('utf8'))
    extraction = json.loads((W / 'extraction_audit/summary.json').read_text('utf8'))
    stamp = datetime.now(TZ).isoformat(timespec='seconds')
    report = f"# 《魔界王子と魅惑のナイトメア ～甘美の口づけ～》汉化补译与排版完成报告\n\n交付时间：{stamp}。版本：v1.1.0，封包修订r3。状态：静态核验通过，未进行游戏运行验收（`runtime_tested: false`）。\n\n## 成品\n\n- 正式补丁：`{target}`\n- 工作区交付副本：`{path}`\n- 大小：{pkg['bytes']:,}字节（约{pkg['bytes'] / 1048576:.1f} MiB）。\n- SHA-256：`{pkg['sha256']}{_ptp_config.value('input_28abe41409')}{len(required):,}字符在四个最终字体中均有映射及非空渲染；保留{layout['fonts']['Regular']['characters']:,}{_ptp_config.value('text_data_9efa812a76')}{script['changed_wrap_fields']:,}{_ptp_config.value('text_data_9ef20871e3')}{layout['max_line_width']:.3f} / 800；超宽0，禁则行首0。\n- 明确行数分布：{layout['page_row_counts']}；最大保守文字高度{layout['max_body_conservative_height']:.3f}，低于正文框高150。\n- 三个选择按钮内Text可用宽820−160=660；360条选项原30px，最大宽{choice['max_width']:.3f}{_ptp_config.value('text_data_c0ef023aa1')}"
    report_path = out / '汉化补丁完成报告_v1.1.0_r3.md'
    report_path.write_text(report, 'utf8')
    install_path = out / '安装说明_v1.1.0_r3.txt'
    install_path.write_bytes(instructions)
    (out / '补丁文件清单_v1.1.0_r3.json').write_bytes(manifest)
    shutil.copyfile(report_path, target_dir / (path.stem + '_完成报告.md'))
    shutil.copyfile(install_path, target_dir / (path.stem + '_安装说明.txt'))
    shutil.copyfile(out / '补丁文件清单_v1.1.0_r3.json', target_dir / (path.stem + '_文件清单.json'))
    durable = Path(_ptp_config.value('input_c1e6589804'))
    assert not durable.exists(), 'Inspect existing durable audit before retry.'
    durable.mkdir()
    for name in ['source_inputs.json', 'font_approval_v3.json', 'wording_freeze_summary.json', 'supplement_ledger.json', 'normalized_database_context_review.json', 'supplement_donor_exact_candidates.json', 'full_font_bake_audit.json', 'final_required_characters.json', 'wrap_review_decisions.json', 'wrap_manual_review_audit.json', 'native_advance_wrap_corrections_r2.json', 'native_advance_wrap_corrections_r3.json', 'sealed_script_verification.json', 'sealed_metadata_verification.json', 'sealed_exefs_verification.json', 'sealed_embedded_font_verification.json', 'sealed_glyph_and_layout_verification.json', 'sealed_choice_layout_verification.json', 'sealed_full_corpus_raster_verification.json', 'sealed_title_fade_verification.json', 'final_source_preservation.json', 'native_structure.json', 'module_literal_scan_scope.json', 'choice_geometry.json', 'text_virtual_width_slots.json', 'release_verification.json']:
        shutil.copyfile(W / name, durable / name)
    for name in ['reviewed_text_frozen.jsonl', 'wrapped_text_revision3.jsonl']:
        shutil.copyfile(W / name, durable / name)
    scripts = durable / '制作脚本'
    scripts.mkdir()
    for scriptfile in W.glob('*.py'):
        shutil.copyfile(scriptfile, scripts / scriptfile.name)
    shutil.copyfile(report_path, durable / report_path.name)
    shutil.copyfile(out / '成品静态排版抽查.png', durable / '成品静态排版抽查.png')
    state = json.loads((W / 'project_state.json').read_text('utf8'))
    state.update(phase='delivered_static_verified_awaiting_user_acceptance', formal_patch_built=True, font_confirmation_pending=False, approved_candidate='v3', updated_at=stamp, pending_macro_difference_candidates=0, known_character_count=len(required), known_required_characters_covered=True, remaining=[], runtime_tested=False, final_patch=str(target), final_patch_sha256=pkg['sha256'], durable_audit=str(durable), cleanup_performed=False)
    save(W / 'project_state.json', state)
    receipt = dict(status='DELIVERED_STATIC_VERIFIED', delivered_at=stamp, patch=str(target), workspace_copy=str(path), bytes=pkg['bytes'], sha256=pkg['sha256'], target_readback_sha256=file_sha(target), source_inputs_preserved=True, old_patch_preserved=True, runtime_tested=False, cleanup_performed=False, report=str(report_path), installation_instructions=str(install_path), durable_audit=str(durable))
    save(out / '交付核验_v1.1.0_r3.json', receipt)
    save(durable / '交付核验_v1.1.0_r3.json', receipt)
    progress(f"v1.1.0 r3已交付到指定NS目录，复制后SHA256一致：{pkg['sha256']}。939脚本、54字体、116界面字段、6原生后备文字及11姓名宏修复均有静态回读证据；没有运行/安装或清理，等待用户成品验收。")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
