"""Stage a manual PSV rePatch delta and create an unpublished candidate ZIP."""
from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import datetime
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from project import ROOT, SOURCE_DLL, load, save, sha, log
VERSION = '0.1.0'
TITLE = 'PCSG01049'
ARCHIVE_NAME = f'TYB_FAN_DISC_{TITLE}_zhCN_v{VERSION}_975_20261205.zip'
OUT = Path(_ptp_config.value('input_fa5374f853'))

def main():
    checks = load(ROOT / 'build/resource_independent_verification_build.json')
    managed = load(ROOT / 'build/managed_independent_verification.json')
    assert checks['status'] == 'PASS' and checks['cumulative_page_overflow_count'] == 0
    assert managed['literal_sites_checked'] == 3039
    assert not load(ROOT / 'build/single_line_label_audit.json')['overflows']
    stage = ROOT / f'build/release_stage_v{VERSION}'
    assert not stage.exists(), 'Read existing stage/candidate status before changing an interrupted release.'
    assert not (OUT / ARCHIVE_NAME).exists(), 'Never overwrite a prior delivered ZIP.'
    runtime = {f'rePatch/{TITLE}/archive.psarc': ROOT / 'build/payload/archive.psarc', f'rePatch/{TITLE}/Media/Managed/Assembly-CSharp.dll': ROOT / 'build/payload/Media/Managed/Assembly-CSharp.dll'}
    for relative, source in runtime.items():
        dest = stage / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)
    source_files = {'archive.psarc': {'sha256': sha(ROOT / 'dec/archive.psarc'), 'size': (ROOT / 'dec/archive.psarc').stat().st_size}, 'Media/Managed/Assembly-CSharp.dll': {'sha256': sha(SOURCE_DLL), 'size': SOURCE_DLL.stat().st_size}}
    sfo = load(ROOT / 'build/source_sfo_public.json')
    readme = f"TOKYO ヤマノテ BOYS for V FAN DISC 简体中文汉化补丁 v{VERSION}\n目标平台：PlayStation Vita；TITLE_ID：PCSG01049\n内容 ID：{sfo['CONTENT_ID']}\n源 param.sfo：APP_VER={sfo['APP_VER']}；VERSION={sfo['VERSION']}{_ptp_config.value('text_data_e6ae745531')}"
    (stage / 'README_简体中文.txt').write_text(readme, encoding='utf8')
    docs = stage / 'docs'
    docs.mkdir()
    font_dir = Path(_ptp_config.value('input_5e59f15b84'))
    shutil.copy2(font_dir / 'OFL.txt', docs / 'FONT_OFL.txt')
    shutil.copy2(font_dir / 'font_provenance.json', docs / 'font_provenance.json')
    shutil.copy2(ROOT / 'db/LICENSE', docs / 'TRANSLATION_LICENSE.txt')
    translation_source = {'archive_name': '[PSV-JP]TOKYOヤマノテBOYS for V FAN DISC[20261022].zip', 'database_name': 'TOKYOヤマノテBOYS for V FAN DISC.sqlite', 'database_sha256': sha(ROOT / 'db/TOKYOヤマノテBOYS for V FAN DISC.sqlite'), 'source_description': (ROOT / 'db/说明.txt').read_text(encoding='utf-8-sig'), 'declared_license': 'CC BY-NC-ND 4.0; original supplied license reproduced verbatim', 'matching': 'exact, then NFKC/whitespace/name-aware candidates with context review', 'supplement_translation': 'current model directly, no external translation API', 'missing_unique_sources': 2199, 'directly_translated': 1918, 'reviewed_prior_candidates': 115, 'identifiers_or_symbols_retained': 166, 'full_corpus_human_proofreading': False}
    (docs / 'translation_source.txt').write_text(json.dumps(translation_source, ensure_ascii=False, indent=2), encoding='utf8')
    save(docs / 'source_version.json', {'title_id': TITLE, 'content_id': sfo['CONTENT_ID'], 'app_ver': sfo['APP_VER'], 'version': sfo['VERSION'], 'hash_domain': 'decrypted resource bytes', 'original_files': source_files})
    font_evidence = load(ROOT / 'build/font_report.json')
    font_evidence['font_only_stage_asset_sha256'] = font_evidence.pop('asset_sha256')
    evidence = {'resource_readback': checks, 'managed_readback': managed, 'single_line_labels': load(ROOT / 'build/single_line_label_audit.json'), 'cumulative_page_summary': load(ROOT / 'build/native_cumulative_summary.json'), 'font': {k: v for k, v in font_evidence.items() if k != 'special_mapping_exceptions'}, 'font_special_mapping_exception_count': len(load(ROOT / 'build/font_special_mapping_exceptions.json')), 'unavoidable_punctuation_record_count': len(load(ROOT / 'build/unavoidable_punctuation_continuations.json')), 'native_os_trophy_translated': False, 'runtime_tested': False}
    save(docs / 'static_verification.json', evidence)
    sums = ''.join((f'{sha(stage / rel)}  {rel}\n' for rel in sorted(runtime)))
    (stage / 'SHA256SUMS.txt').write_text(sums, encoding='utf8')
    files = [{'path': p.relative_to(stage).as_posix(), 'size': p.stat().st_size, 'sha256': sha(p)} for p in sorted(stage.rglob('*')) if p.is_file()]
    manifest = {'game': 'TOKYO ヤマノテ BOYS for V FAN DISC', 'title_id': TITLE, 'version': VERSION, 'target_platform': 'PSV', 'deployment': 'manual rePatch overlay', 'runtime_paths': sorted(runtime), 'runtime_tested': False, 'system_trophy_text_translated': False, 'files': files}
    save(stage / 'manifest.json', manifest)
    candidate = ROOT / 'build' / ARCHIVE_NAME
    assert not candidate.exists()
    with zipfile.ZipFile(candidate, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(stage.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(stage).as_posix())
    save(ROOT / 'build/release_candidate.json', {'candidate': str(candidate), 'stage': str(stage), 'destination': str(OUT / ARCHIVE_NAME), 'sha256': sha(candidate), 'size': candidate.stat().st_size, 'status': 'unpublished_pending_zip_readback', 'runtime_paths': sorted(runtime)})
    log('已生成待核验发行候选：仅两个rePatch运行文件及说明许可；尚未发布，继续重开ZIP及包内资源独立验证。')
if __name__ == '__main__':
    main()
