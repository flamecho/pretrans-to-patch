"""Archive accepted Sorayume sources/evidence before an explicit recycle step."""
import _ptp_source_config_a1a52ea8d4 as _ptp_config
from collections import Counter
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
HERE = Path(__file__).resolve().parent
CASE = HERE.parent
SKILL = CASE.parents[2]
WORK = Path(_ptp_config.value('input_6265c52c55'))
REPORTS = Path(_ptp_config.value('input_5b5eeba416'))
DURABLE = REPORTS / '[NS-JP]ソラユメ_补译排版_v1.1.1_20261205'
OUT = Path(_ptp_config.value('input_8af30391ec'))
FONTS = Path(_ptp_config.value('input_186a9e9d6e'))
SOURCE = Path(_ptp_config.value('input_ced9021c80'))
DATABASE = Path(_ptp_config.value('input_37e3b6cbef'))
PACKAGE = OUT / '[NS-JP]ソラユメ_v1.1.1_简体中文补丁_20261205.zip'
EXPECTED = '3442515c162ddfc52896d69125a1bd7c0d26fc5c3a297534421b51865e760075'

def stamp():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def log(message):
    line = f'\n- {stamp()}《ソラユメ》验收归档：{message}\n'
    for path in [HERE / '进度.md', Path(_ptp_config.value('input_c822e3a1ba'))]:
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)

def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        raise FileExistsError(dst)
    shutil.copy2(src, dst)
    assert sha(src) == sha(dst)

def main():
    assert SKILL.name == 'pretrans-to-patch' and sha(PACKAGE) == EXPECTED
    receipt = json.loads((WORK / 'FINAL_RELEASE.json').read_text('utf-8'))
    assert receipt['sha256'] == EXPECTED and receipt['runtime_tested'] is False
    acceptance = {'recorded': stamp(), 'user_acceptance': True, 'user_text_excerpt': '已验收。', 'user_authorized': 'Improve the skill, archive reusable material first, then recycle task-only disposable outputs; preserve finished patches; no permanent deletion.', 'accepted_package': str(PACKAGE), 'bytes': PACKAGE.stat().st_size, 'sha256': EXPECTED, 'runtime_tested': False, 'agent_observed_runtime': False, 'acceptance_does_not_supply_additional_runtime_test_details': True}
    dump(HERE / 'acceptance.json', acceptance)
    protected = []
    for path in sorted(OUT.glob('*ソラユメ*')):
        if path.is_file():
            protected.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path), 'last_write_ns': path.stat().st_mtime_ns, 'role': 'existing_release_or_delivery_document'})
    for path in [DATABASE] + sorted((p for p in FONTS.rglob('*') if p.is_file())):
        protected.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path), 'last_write_ns': path.stat().st_mtime_ns, 'role': 'source_database_or_shared_font'})
    assert len(protected) >= 10
    dump(HERE / 'protected-inputs-and-releases.json', {'files': protected, 'source_game': {'path': str(SOURCE), 'bytes': SOURCE.stat().st_size, 'last_write_ns': SOURCE.stat().st_mtime_ns, 'identity_evidence': str(DURABLE / 'source_verification.json'), 'note': 'Original XCI is never a cleanup target; verified program NCA/source digest remains in the source evidence.'}, 'protected_paths': [str(SOURCE), str(DATABASE), str(FONTS), str(OUT), str(REPORTS), _ptp_config.value('input_d1867199c4'), _ptp_config.value('input_c23c6213a5'), _ptp_config.value('input_2aad1962fc')]})
    freeze = subprocess.run([str(WORK / '.venv/Scripts/python.exe'), '-B', '-m', 'pip', 'freeze'], text=True, encoding='utf-8', capture_output=True, check=True).stdout
    (HERE / 'requirements-lock.txt').write_text(freeze, encoding='utf-8')
    dependencies = {'original_work_root': str(WORK), 'requirements': 'requirements-lock.txt', 'licensed_font_cache': str(FONTS), 'source_game': str(SOURCE), 'translation_database': str(DATABASE), 'source_inputs_embedded_in_skill': False, 'external_format_readers': _ptp_config.value('input_824553d3ae'), 'workspace_tools': _ptp_config.value('input_c23c6213a5'), 'source_snapshots_are_title_locked': True, 'do_not_execute_historical_builders_in_the_skill_folder': True, 'restore_strategy': 'Copy sources to a new isolated work root, recover the exact XCI inputs through version-verified readers, recover text plans from the durable ZIP and use the retained licensed fonts. Recheck hardcoded paths before adapting; never rebuild over the accepted package.'}
    dump(HERE / 'dependencies.json', dependencies)
    source_files = sorted(WORK.glob('*.py')) + sorted((WORK / 'adapters').glob('*.py'))
    for src in source_files:
        copy(src, CASE / 'sources' / src.relative_to(WORK))
    dump(CASE / 'sources/source-status.json', {'historical_snapshots': [str(p.relative_to(WORK)).replace('\\', '/') for p in source_files], 'superseded': {'wrap_frozen_text_initial_candidate.py': 'Before contextual phrase, numeric-expression and adjacent-name protection; not the accepted planner.', 'make_font_approval_preview.py': 'Earlier proposal path; only immutable approved previews/v4 and the v4 raster settings were used for the accepted fonts.'}, 'immutable_preview_producer': 'make_font_approval_preview_v4.py; do not rerun over approved outputs', 'current_build_entrypoints': ['prepare_text_targets.py', 'wrap_frozen_text.py', 'compile_patch_payload.py', 'package_release.py'], 'independent_readback': ['verify_release.py', 'verify_native_loader.py', 'verify_native_encoding.py'], 'native_addresses_title_ids_metrics_and_inputs_are_not_generic_defaults': True})
    evidence_files = ['source_verification.json', 'translation_audit.json', 'final_verification.json', 'native_encoding_cpu_proof.json', 'native_layout_cpu_proof.json', 'native_loader_cpu_proof.json', 'FONT_APPROVAL_USER_RECORD.json', 'text_plan/wording_changes.json', 'text_plan/unresolved_controls.json', 'text_plan/nameplate_coverage.json', 'layout_ready/proof.json', 'layout_ready/height_review.json', 'payload_ready/proof.json']
    for name in evidence_files:
        copy(WORK / name, CASE / 'evidence' / name)
    fonts = json.loads((WORK / 'fonts_ready/proof.json').read_text('utf-8'))
    native = json.loads((WORK / 'native_ready/proof.json').read_text('utf-8'))
    approval = json.loads((WORK / 'previews/v4/font_approval_plan.json').read_text('utf-8'))
    coverage = json.loads((WORK / 'romfs_carrier_coverage.json').read_text('utf-8'))
    compact = {'runtime_tested': False, 'required_characters': fonts['required_characters'], 'required_han': fonts['required_han'], 'extension_count': len(fonts['extension']), 'extra_ascii_encoding': fonts['extra_ascii_encoding'], 'extra_ascii_contract': fonts['extra_ascii_contract'], 'unicode_table': fonts['unicode_table'], 'approved_sample_checks': fonts['approved_sample_checks'], 'faces': [{k: face[k] for k in ['native_face', 'cell', 'replacement_family', 'font_path', 'font_sha256', 'raster_size', 'common_baseline_y', 'synthetic_emboldening', 'baked_outline', 'native_records']} for face in approval['faces']], 'baked_faces': {name: {'sha256': item['sha256'], 'bytes': item['bytes'], 'size': item['size'], 'glyph_cells': len(item['glyphs'])} for name, item in fonts['font_assets'].items()}, 'native': {k: native[k] for k in ['build_id', 'source_nso_sha256', 'source_flat_sha256', 'patched_flat_sha256', 'ips32_sha256', 'ips32_bytes', 'visible_entries', 'relocated_entries', 'code_bytes_unchanged']}, 'romfs': {'files': coverage['files'], 'containers': [{'index': c['index'], 'count': c['count'], 'png_signatures_checked': c['png_signatures_checked'], 'other_signatures': dict(Counter((m['classification'] for m in c['non_png_headers'])))} for c in coverage['containers']]}}
    dump(CASE / 'evidence/compact-font-native-carrier-proof.json', compact)
    for name in ['FONTMARU_原版与中文十字对比.png', 'FONTMIN_原版与中文十字对比.png', '两字体_标点与共同基线附核.png', '两字体_汉字标点混排附核.png']:
        copy(WORK / 'previews/v4' / name, CASE / 'previews' / name)
    copy(WORK / 'final_typography_static.png', CASE / 'previews/final_typography_static.png')
    copy(WORK / 'previews/v4/independent_preview_verification.json', CASE / 'evidence/independent_preview_verification.json')
    for name in ['FONT_PROVENANCE.json', 'LICENSE.txt', 'LICENSE-SourceHanSerif.txt']:
        copy(FONTS / name, CASE / 'font-notices' / name)
    with zipfile.ZipFile(PACKAGE) as package:
        for name in ['manifest.json', 'SHA256SUMS.txt', '安装说明.txt', '补译与验证说明.txt']:
            (CASE / 'evidence' / name).write_bytes(package.read(name))
    selected = []
    for path in sorted(WORK.rglob('*')):
        if not path.is_file() or '.venv' in path.parts:
            continue
        if path.suffix.lower() in ('.py', '.json', '.jsonl', '.txt', '.md'):
            selected.append(path)
        elif path.suffix.lower() == '.dat' and 'layout_ready' in path.parts:
            selected.append(path)
        elif path.suffix.lower() == '.png' and 'previews' in path.parts and ('atlas' not in path.name.lower()):
            selected.append(path)
        elif path.name == 'final_typography_static.png':
            selected.append(path)
    audit_zip = DURABLE / '完整文本与构建审计_验收归档.zip'
    members = {}
    with zipfile.ZipFile(audit_zip, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src in selected:
            name = str(src.relative_to(WORK)).replace('\\', '/')
            z.write(src, name)
            members[name] = {'bytes': src.stat().st_size, 'sha256': sha(src)}
    with zipfile.ZipFile(audit_zip) as z:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        assert set(z.namelist()) == set(members)
        for name, expected in members.items():
            h, size = (hashlib.sha256(), 0)
            with z.open(name) as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    size += len(chunk)
                    h.update(chunk)
            assert size == expected['bytes'] and h.hexdigest() == expected['sha256']
    dump(DURABLE / '完整文本与构建审计_成员清单.json', {'archive': str(audit_zip), 'archive_sha256': sha(audit_zip), 'members': members})
    dump(HERE / 'durable-audit.json', {'path': str(audit_zip), 'bytes': audit_zip.stat().st_size, 'sha256': sha(audit_zip), 'members': len(members), 'uncompressed_bytes': sum((m['bytes'] for m in members.values())), 'zip_readback': 'PASS', 'excluded': 'No XCI/NCA/NSO/main image, key, full font atlas, native payload/IPS, release ZIP, SQLite or local virtual environment.'})
    assert sha(PACKAGE) == EXPECTED
    dump(HERE / 'progress-state.json', {'stop': False, 'phase': '源码、字库样本和完整冻结审计已分别归档并逐成员回读；正在完成技能验证与回收清单'})
    log(f'已归档{len(source_files)}份本作源码、紧凑字体/加载证明及原生字库预览；完整冻结文本和分析保存为{len(members)}成员的持久ZIP并逐成员核验。补丁哈希未变。')
    print(json.dumps({'source_snapshots': len(source_files), 'durable_members': len(members), 'durable_zip_bytes': audit_zip.stat().st_size, 'durable_zip_sha256': sha(audit_zip), 'accepted_package_unchanged': True}, ensure_ascii=False))
if __name__ == '__main__':
    main()
