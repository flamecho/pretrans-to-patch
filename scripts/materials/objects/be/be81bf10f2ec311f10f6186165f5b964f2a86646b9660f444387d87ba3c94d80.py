"""Stage an exact three-file FD manual overlay; never install or launch it."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import json
import shutil
import zipfile
from fd_common import ROOT, OLD, DURABLE, TITLE, load, save, sha, log
VERSION = '0.2.0'
NAME = f'TOKYO_YAMANOTE_BOYS_FAN_PSV_v{VERSION}_MAIN标准重制_待复测_20261205.zip'
DESTINATION = Path(_ptp_config.value('input_86e8c24080')) / NAME

def main():
    resources = load(ROOT / 'resources/independent_verification_build.json')
    native = load(ROOT / 'native_ui/independent_verification_build.json')
    module = load(ROOT / 'native_ui/module_verification.json')
    assert resources['cumulative_page_overflows'] == 0 and (not resources['missing_codepoints'])
    assert native['ui_fields'] == 3043 and native['new_methods_or_external_helpers'] == 0
    assert module['all_5_segment_payloads_exact'] and module['both_embedded_and_mirrored_elf_views_verified']
    source_files = {'archive.psarc': OLD / 'dec/archive.psarc', 'Media/Managed/Assembly-CSharp.dll': OLD / 'dec/Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx': OLD / 'dec/Media/Modules/MonoAssembliesPSP2.suprx'}
    payload = {'archive.psarc': ROOT / 'resources/archive.psarc', 'Media/Managed/Assembly-CSharp.dll': ROOT / 'native_ui/Media/Managed/Assembly-CSharp.dll', 'Media/Modules/MonoAssembliesPSP2.suprx': ROOT / 'native_ui/Media/Modules/MonoAssembliesPSP2.suprx'}
    assert sha(payload['archive.psarc']) == resources['archive_sha256']
    assert sha(payload['Media/Managed/Assembly-CSharp.dll']) == native['dll_sha256']
    assert sha(payload['Media/Modules/MonoAssembliesPSP2.suprx']) == module['sha256']
    stage = ROOT / f'release_stage_v{VERSION}'
    candidate = ROOT / NAME
    assert not stage.exists() and (not candidate.exists()) and (not DESTINATION.exists())
    stage.mkdir()
    runtime = []
    for relative, source in payload.items():
        member = f'app/{TITLE}/{relative}'
        target = stage / member
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        assert sha(target) == sha(source)
        runtime.append(member)
    sfo = load(OLD / 'build/source_sfo_public.json')
    font = load(ROOT / 'font/report.json')
    source = {'title_id': TITLE, 'content_id': sfo['CONTENT_ID'], 'app_ver': sfo['APP_VER'], 'version': sfo['VERSION'], 'mvid': load(ROOT / 'source_metadata_lock.json')['mvid'], 'hash_domain': 'decrypted original file bytes', 'original_files': {name: {'sha256': sha(path), 'size': path.stat().st_size} for name, path in source_files.items()}}
    eboot = OLD / 'app' / TITLE / 'eboot.bin'
    if eboot.is_file():
        source['eboot_reference_only_not_packaged_or_modified'] = {'sha256': sha(eboot), 'size': eboot.stat().st_size}
    docs = stage / '说明与许可'
    docs.mkdir()
    save(docs / '源版本.json', source)
    save(docs / '字体与覆盖.json', font)
    save(docs / '资源与全文静态核验.json', resources)
    save(docs / '原布局UI与AOT独立核验.json', native)
    save(docs / '原生模块双视图核验.json', module)
    save(docs / '排版核验.json', load(ROOT / 'layout_report.json'))
    save(docs / '本次补译与精修.json', {'five_retained_English_text_supplements': load(ROOT / 'translation_supplement_ledger.json'), 'one_source_checked_summary_refinement': load(ROOT / 'managed_translation_refinement.json'), 'wrap_only_phase_preserves_the_new_frozen_targets': True})
    font_dir = Path(_ptp_config.value('input_e1077deece'))
    shutil.copy2(font_dir / 'v3.200/LICENSE.txt', docs / '寒蝉全圆体许可.txt')
    shutil.copy2(font_dir / 'FONT_PROVENANCE_v3.200.json', docs / '字体来源.json')
    shutil.copy2(Path(font['preview']), docs / '原版_MAIN已验收_FD实际字库十字对比.png')
    shutil.copy2(OLD / 'db/LICENSE', docs / '译库原始许可.txt')
    translation = {'database_name': 'TOKYOヤマノテBOYS for V FAN DISC.sqlite', 'database_sha256': sha(OLD / 'db/TOKYOヤマノテBOYS for V FAN DISC.sqlite'), 'source_description': (OLD / 'db/说明.txt').read_text('utf-8-sig'), 'declared_license': 'CC BY-NC-ND 4.0; supplied original license reproduced verbatim', 'preferred_field': 'artificialtrans.machineTrans[rengong]', 'matching': 'Exact then conservative whitespace/NFKC/default-name-aware candidate matching with context checks', 'direct_supplementation': 'Current model directly; no external translation API', 'previous_direct_supplement_unique_sources': 1918, 'previous_context_reviewed_candidates': 115, 'main_standard_revision': '5 English dialogue/end cards directly supplemented; 1 summary refined separately before refreezing', 'full_corpus_human_proofread': False}
    save(docs / '译库来源.json', translation)
    text = f"TOKYO ヤマノテ BOYS for V FAN DISC 简体中文补丁 v{VERSION}\n2026-12-05 · MAIN已验收标准重制 · 静态核验通过，等待用户运行复测\nTITLE_ID：{TITLE}；CONTENT_ID：{sfo['CONTENT_ID']}\n原版APP_VER={sfo['APP_VER']}；VERSION={sfo['VERSION']}{_ptp_config.value('text_data_8263019c50')}{TITLE}/下以下三个现有文件整组复制到游戏目录之外备份。\n3. 仅将本包app/{TITLE}{_ptp_config.value('text_data_14bfb1b220')}"
    (stage / '使用说明.txt').write_text(text, encoding='utf-8')
    (stage / 'SHA256SUMS.txt').write_text(''.join((f'{sha(stage / name)}  {name}\n' for name in sorted(runtime))), encoding='utf-8')
    files = [{'path': p.relative_to(stage).as_posix(), 'size': p.stat().st_size, 'sha256': sha(p)} for p in sorted(stage.rglob('*')) if p.is_file()]
    manifest = {'game': 'TOKYO ヤマノテ BOYS for V FAN DISC', 'title_id': TITLE, 'version': VERSION, 'target_platform': 'PSV game / compatible Vita3K unsigned environment', 'deployment': 'manual exact-three-file app overlay', 'runtime_paths': sorted(runtime), 'runtime_tested': False, 'bootability_verified': False, 'system_trophy_text_translated': False, 'files': files}
    save(stage / 'manifest.json', manifest)
    with zipfile.ZipFile(candidate, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(stage).as_posix())
    save(ROOT / 'release_candidate.json', {'candidate': str(candidate), 'stage': str(stage), 'destination': str(DESTINATION), 'sha256': sha(candidate), 'size': candidate.stat().st_size, 'runtime_paths': sorted(runtime), 'status': 'candidate_pending_final_zip_readback'})
    state = load(ROOT / 'plan.json')
    for index, step in enumerate(state['steps']):
        step['status'] = 'completed' if index < 3 else 'in_progress'
    save(ROOT / 'plan.json', state)
    log(_ptp_config.value('text_data_fde9dade3f'))
if __name__ == '__main__':
    main()
