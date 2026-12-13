"""Package the approved font-only Hyakki PSP revision without changing v0.1.1."""
from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import importlib.util
import json
from pathlib import Path
import zipfile
from hyakki_intake import WORK, REPORT, progress, save_json
PROJECT = WORK / 'patcher_v0_1_2_growth'
DELIVERY = Path(_ptp_config.value('input_e9fcd002f2'))
BASELINE = DELIVERY / '百鬼夜行_怪談ロマンス_PSP_简体中文补丁_v0.1.1_20261209.zip'
FONT_ROOT = Path(_ptp_config.value('input_cf523d7a3e'))
PREVIEW = REPORT / '字体预览_寒蝉全圆_v1_20261209_run5'
STAGE = WORK / 'release_v0_1_2'
ARCHIVE = DELIVERY / '百鬼夜行_怪談ロマンス_PSP_简体中文补丁_v0.1.2_20261209.zip'
EVIDENCE = REPORT / '补丁器验证_v0.1.2'
SKILL = Path(_ptp_config.value('input_68dfc3a231'))
EXE_NAME = '百鬼夜行_简体中文补丁_v0.1.2.exe'

def digest_file(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(path):
    return json.loads(Path(path).read_text('utf-8'))

def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

def main():
    assert not STAGE.exists() and (not ARCHIVE.exists())
    assert not (DELIVERY / EXE_NAME).exists()
    assert digest_file(BASELINE) == 'a259378700c085f10e43ada8c3054eb3e263d07ff783eafa84544f4e034e2d7d'
    state = load(REPORT / '当前阶段.json')
    assert state['font_approval_received'] and state['font_approved_version'] == 'chillround_preview_run5'
    manifest = load(PROJECT / 'manifest.json')
    assert manifest['version'] == '0.1.2' and manifest['disc_id'] == 'ULJM06184'
    assert len(manifest['files']) == 49
    changed = [row for row in manifest['files'] if 'operations' in row]
    assert len(changed) == 3
    compatibility = load(EVIDENCE / 'actual_exe_compatibility.json')
    assert compatibility['status'] == 'PASS' and len(compatibility['layouts']) == 5 and (len(compatibility['refusals']) == 8)
    exe = PROJECT / 'dist' / EXE_NAME
    assert compatibility['exe_sha256'] == digest_file(exe)
    cpk = load(REPORT / 'cpk_rebuild_proof_v0.1.2.json')
    assert cpk['modified_members_relative_to_baseline'] == 18
    assert cpk['all_non_font_members_packed_bytes_and_offsets_exact'] and cpk['all_font_members_independently_decompressed']
    assert cpk['scripts_nameplates_choices_and_114_images_unchanged']
    fonts = load(WORK / 'build_v0_1_2/chillround_font_build_proof.json')
    native = load(REPORT / 'native_font_cpu_proof_v0.1.2.json')
    toc = load(REPORT / 'native_cpk_cpu_proof_v0.1.2.json')
    pgd = load(REPORT / 'pgd_rebuild_proof_v0.1.2.json')
    assert native['status'] == toc['status'] == pgd['status'] == 'PASS'
    assert len(native['fonts']) == fonts['font_count'] == 18
    assert toc['all_final_toc_entries_checked'] == 5077
    assert pgd['independent_c_decryption_exact']
    STAGE.mkdir()
    (STAGE / EXE_NAME).write_bytes(exe.read_bytes())
    with zipfile.ZipFile(BASELINE) as prior:
        for name in prior.namelist():
            if name.startswith('LICENSE-') or '译库原始说明' in name or '译库原始许可证' in name:
                (STAGE / name).write_bytes(prior.read(name))
        for name in ('剧情选项图片翻译清单.json',):
            (STAGE / name).write_bytes(prior.read(name))
        inherited_font_source = json.loads(prior.read('字体来源与授权.json').decode('utf-8-sig'))
    (STAGE / 'LICENSE-ChillRoundF.txt').write_bytes((FONT_ROOT / 'LICENSE.txt').read_bytes())
    for name in ('01_寒蝉全圆_21px正文十字预览.png', '02_全18套字库字号变体十字预览.png'):
        (STAGE / name).write_bytes((PREVIEW / name).read_bytes())
    save_json(STAGE / '原版内部文件清单.json', {'disc_id': 'ULJM06184', 'identity_rule': manifest['identity_rule'], 'whole_iso_sha256_audit_only': load(REPORT / 'iso_inventory.json')['iso_sha256'], 'files': [{'path': row['path'], 'size': row['source_size'], 'sha256': row['source_sha256']} for row in manifest['files']]})
    save_json(STAGE / '目标内部文件清单.json', {'disc_id': 'ULJM06184', 'version': '0.1.2', 'files': [{'path': row['path'], 'size': row['target_size'], 'sha256': row['target_sha256'], 'changed': 'operations' in row} for row in manifest['files']]})
    font_info = {'family': '寒蝉全圆体', 'release': 'v3.200', 'license': 'SIL Open Font License 1.1', 'source_url': 'https://github.com/Warren2060/ChillRound/releases/tag/v3.200', 'download_asset': 'ChillRoundF_v3.200.zip', 'source_evidence_retained': str(WORK / 'font_search/github_api_checks.json'), 'weight_mapping': state['approved_weight_mapping'], 'source_fonts': [{'file': name, 'sha256': digest_file(FONT_ROOT / name)} for name in ('ChillRoundFRegular.otf', 'ChillRoundFBold.otf')], 'required_nonspace_codepoints': 3104, 'missing_required_after_fallback': [], 'fallback': {'characters': ['U+2661 ♡', 'U+30F4 ヴ', 'U+33CD ㏍'], 'handling': 'Retain exact v0.1.1 metrics and bitmaps in the fourteen smaller FNTs; 28px fonts do not need these characters.', 'source': 'Inherited approved v2 font set; corresponding licenses and provenance retained.'}, 'images': 'All image rasters remain byte-identical to v0.1.1, including their existing typography.', 'inherited_fonts_for_fallback_and_images': inherited_font_source}
    save_json(STAGE / '字体来源与授权.json', font_info)
    save_json(STAGE / '字体批准记录.json', {'recorded': '2026-12-09T13:08:23+08:00', 'user_approval': '可以', 'preview': 'chillround_preview_run5', 'weight_mapping': state['approved_weight_mapping'], 'font_count': 18, 'approved_preview_sha256': {p.name: digest_file(p) for p in PREVIEW.iterdir() if p.suffix.lower() == '.png'}, 'all_preview_glyph_metrics_and_rasters_match_full_fonts': True, 'approval_scope': 'Build font-only v0.1.2; runtime acceptance remains pending.'})
    save_json(STAGE / '字库重建与覆盖校验.json', fonts)
    save_json(STAGE / '原生字库CPU校验.json', native)
    save_json(STAGE / '制作来源与范围.json', {'game': '百鬼夜行 ～怪談ロマンス～', 'platform': 'PSP', 'disc_id': 'ULJM06184', 'version': '0.1.2', 'date': '2026-12-09', 'baseline_release': str(BASELINE), 'baseline_sha256': digest_file(BASELINE), 'this_revision': 'Rebuild 18 native FNT resources from approved ChillRoundF Regular/Bold outlines; preserve source advances, baseline, encoding, glyph set and specified fallback rasters.', 'unchanged_from_v0_1_1': ['scripts', 'wording', 'dynamic_names', 'control_codes', 'page_boundaries', 'soft_breaks', 'nameplates', 'story_choices', 'all_images', 'EBOOT.BIN'], 'image_scope_inherited': {'redrawn_story_choice_images': 114, 'other_images_excluded': True}, 'untranslated_scope_inherited': ['settings', 'system_prompts', 'other_excluded_interfaces'], 'modified_iso_files': [{k: row[k] for k in ('path', 'source_size', 'target_size', 'source_sha256', 'target_sha256')} for row in changed], 'font_cpk_changed_members_relative_to_v0_1_1': 18, 'unchanged_cpk_members_relative_to_v0_1_1': 5059, 'validation': {'five_iso_layouts': True, 'eight_refusals': True, 'native_font_cpu': True, 'native_toc_entries': 5077, 'authenticated_cache_and_independent_c_decode': True}, 'reported_rendering_issue': {'root_cause': 'Not established by screenshot or isolated CPU tests.', 'status': 'New font candidate prepared; user runtime retest required.'}, 'runtime_tested': False, 'game_or_emulator_launched': False})
    documentation = _ptp_config.value('text_data_1030f8ce35')
    (STAGE / '使用说明.txt').write_text(documentation, 'utf-8-sig')
    with zipfile.ZipFile(STAGE / '补丁器复现源码.zip', 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for name in ('patcher.py', 'patch_engine.py', 'iso_files.py', 'build_windows.py', 'patcher_config.json', 'payload.zip', 'pyinstaller_check_manifest.json', 'build_provenance.json'):
            bundle.write(PROJECT / name, name)
        bundle.writestr('requirements.txt', 'pyinstaller==6.22.3\n')
        bundle.writestr('复现说明.txt', 'Windows x64、Python 3.13.17（含 Tk/Tcl）和 PyInstaller 6.22.3。运行 python build_windows.py --name 百鬼夜行_简体中文补丁_v0.1.2。仅含差分载荷。\n')
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{digest_file(path)}  {path.name}\n' for path in sorted(STAGE.iterdir()) if path.name != 'SHA256SUMS.txt')), 'utf-8')
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for path in sorted(STAGE.iterdir()):
            output.write(path, path.name)
    verifier = module('hyakki_bundle_check_v012', SKILL / 'scripts/verify_release_bundle_zip.py')
    zip_proof = verifier.verify_bundle(ARCHIVE, STAGE)
    save_json(REPORT / 'final_zip_member_proof_v0.1.2.json', zip_proof)
    (DELIVERY / EXE_NAME).write_bytes(exe.read_bytes())
    assert digest_file(DELIVERY / EXE_NAME) == digest_file(exe)
    result = {'archive': str(ARCHIVE), 'size': ARCHIVE.stat().st_size, 'sha256': digest_file(ARCHIVE), 'members': len(zip_proof['members']), 'exe': str(DELIVERY / EXE_NAME), 'exe_sha256': digest_file(exe), 'runtime_tested': False, 'sealed_zip_recheck_pending': True}
    ARCHIVE.with_suffix('.zip.sha256').write_text(f"{result['sha256']}  {ARCHIVE.name}\n", 'utf-8')
    save_json(REPORT / 'final_delivery_candidate_v0.1.2.json', result)
    progress(f"v0.1.2已打包候选：ZIP {result['size']}字节，CRC/全成员散列通过，正在核验封包内EXE并用其重新生成隔离ISO。")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
