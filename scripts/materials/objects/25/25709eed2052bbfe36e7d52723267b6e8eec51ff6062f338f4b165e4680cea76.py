"""Freeze original-title metadata and read-only checks; never create an ISO."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import contextlib
import io
import json
import shutil
import sys
from pathlib import Path
import build_production_fonts_20261204 as production
import build_script_visible_text_20261204 as script
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
ISO_TOOLS = WORK / 'packaging/iso_build'
sys.path.insert(0, str(ISO_TOOLS))
sys.path.insert(0, str(WORK / 'packaging'))
from build_install_candidate import make_parser
from relocate_install_iso import make_plan
from title_metadata import parse_sfo
from miyako_iso_patcher import APP_TITLE
TITLE = '雅恋 ～MIYAKO～ あわゆきのうたげ'
ROOT = WORK / 'production_title_metadata_20261204_r2'
REPORT = AUDIT / 'original_game_title_restore_validation_20261204_r1.json'
POLICY = WORK / 'packaging/release_title_policy_20261204_r2.json'

def main():
    if any((p.exists() for p in (ROOT, REPORT, POLICY))):
        raise FileExistsError('Preserve prior title-restoration records')
    source_sfo = WORK / 'source/PSP_GAME/PARAM.SFO'
    sfo = source_sfo.read_bytes()
    if len(sfo) != 560 or production.sha(source_sfo) != '38e8c79f787ebfe13632cd810905515d2771e414873d7befd13254768815ec29' or parse_sfo(sfo)['TITLE']['value'] != TITLE:
        raise ValueError('Original source PARAM.SFO/title differs')
    proposals_file = AUDIT / 'script_visible_translation_proposals_20261204_r3.json'
    proposals = production.read_json(proposals_file)
    baseline = production.read_json(AUDIT / 'script_visible_translation_proposals_20261204_r2.json')
    modified = []
    for old, new in zip(baseline['items'], proposals['items']):
        if old['location'] != new['location']:
            raise ValueError('Reviewed literal identities changed')
        if old['target'] != new['target']:
            modified.append(new['location'])
    if len(modified) != 2 or proposals['actually_translated_literal_records'] != 53:
        raise ValueError('Unexpected visible proposal changes')
    archive = production.read_json(WORK / 'production_script_archive_20261204_r3/archive_validation.json')
    if archive['status'] != 'PASS' or archive['archive_members'] != 43 or archive['readback_raw_member_differences'] != 0 or (archive['proposals_sha256'] != production.sha(proposals_file)):
        raise ValueError('New script archive does not exactly match restored title proposals')
    override = WORK / 'production_script_archive_20261204_r3/readback/script/override.nut.m'
    functions = dict(script.functions(script.parse(override.read_bytes())))
    constructor = functions['main/52:constructor']
    if constructor.literals[22] != ('str', TITLE) or constructor.literals[26] != ('str', TITLE + '的安装数据。'):
        raise ValueError('Independent archive readback title literals differ')
    required_args = ['--replacements', 'unused-readonly-test.json', '--output-dir', 'unused-readonly-test']
    default = make_parser().parse_args(required_args)
    explicit = make_parser().parse_args(required_args + ['--keep-original-title'])
    if default.title_metadata is not None or explicit.title_metadata is not None or (not explicit.keep_original_title):
        raise ValueError('Original-title CLI policy is not default and explicit')
    rejected = False
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            make_parser().parse_args(required_args + ['--keep-original-title', '--title-metadata', 'old-receipt.json'])
        except SystemExit as error:
            rejected = error.code == 2
    if not rejected:
        raise ValueError('Conflicting title CLI modes were accepted')
    native_receipt = WORK / 'production_native_eboot_20261204_r1/native_eboot_validation.json'
    native = production.read_json(native_receipt)
    if Path(default.native_eboot).resolve() != native_receipt.resolve() or production.sha(Path(native['replacement'])) != '1b615358e297817e8e91b7e8fdb86cd0054a21fe46038b83048622410fd6e296':
        raise ValueError('Native Chinese fatal EBOOT baseline changed')
    if APP_TITLE != TITLE + ' · 汉化补丁工具':
        raise ValueError('GUI display name differs from the requested original game title')
    identity = production.read_json(AUDIT / 'source_identity.json')
    native_root = production.read_json(WORK / 'plain/fileinfo.json')
    plan = make_plan(Path(identity['iso']), (WORK / 'source/PSP_GAME/INSDIR/INSTALL.BIN').stat().st_size, (WORK / 'source/PSP_GAME/USRDIR/fileinfo.psb.m').stat().st_size, {'size': identity['iso_size'], 'sha256': identity['iso_sha256']}, native_root, True, title_metadata=None, native_eboot=native_receipt)
    plan.pop('tree')
    if plan['title_metadata'] is not None or plan['preserved_original_title']['source_sha256'] != production.sha(source_sfo) or plan['preserved_original_title']['title'] != TITLE:
        raise ValueError('Read-only real-source plan does not preserve the complete original SFO/title')
    ROOT.mkdir()
    shutil.copy2(source_sfo, ROOT / 'PARAM.SFO')
    if (ROOT / 'PARAM.SFO').read_bytes() != sfo:
        raise ValueError('Versioned original-title metadata copy differs')
    preservation = {'date': '2026-12-04', 'status': 'PASS_PRESERVE_ORIGINAL_TITLE', 'game_title': TITLE, 'mode': 'keep_original_title', 'replacement_required': False, 'source': str(source_sfo), 'source_sha256': production.sha(source_sfo), 'versioned_reference_copy': str(ROOT / 'PARAM.SFO'), 'versioned_reference_sha256': production.sha(ROOT / 'PARAM.SFO'), 'bytes': len(sfo), 'changed_byte_count': 0, 'all_other_sfo_fields_preserved': True, 'do_not_pass_as_title_replacement_receipt': True, 'iso_written': False, 'runtime_tested': False}
    production.write_json(ROOT / 'original_title_preservation.json', preservation)
    production.write_json(ROOT / 'real_source_readonly_plan.json', plan)
    policy = {'date': '2026-12-04', 'status': 'CURRENT_ORIGINAL_TITLE_POLICY', 'game_title': TITLE, 'gui_title': APP_TITLE, 'default_exe_stem': TITLE + '_PSP_汉化补丁', 'default_iso_suggestion': TITLE + '_简体中文.iso', 'iso_build_title_argument': '--keep-original-title', 'title_replacement_receipt': None, 'native_eboot_receipt': str(native_receipt), 'script_proposals': str(proposals_file), 'script_archive': str(WORK / 'production_script_archive_20261204_r3'), 'historical_candidates_kept_not_overwritten': [str(WORK / 'production_title_metadata_20261204_r1'), str(WORK / 'production_script_archive_20261204_r2'), str(WORK / 'packaging/exe_release_r1')], 'historical_release_requires_rebuild_before_distribution': True, 'new_iso_or_exe_generated': False}
    production.write_json(POLICY, policy)
    report = {'status': 'PASS_LOCAL_TITLE_METADATA_RESTORE_NO_ISO_BUILT', 'date': '2026-12-04', 'game_title': TITLE, 'script_title_literal_changes': 2, 'other_reviewed_targets_unchanged': 52, 'audited_literal_records': 54, 'actually_translated_literal_records': 53, 'script_archive_members_independently_readback': 43, 'instruction_changes': 0, 'whole_source_sfo_byte_identical': True, 'sfo_sha256': production.sha(source_sfo), 'cli_default_and_explicit_keep_original_title': 'PASS', 'conflicting_title_cli_arguments_rejected': True, 'native_eboot_r1_preserved': True, 'read_only_real_source_plan': str(ROOT / 'real_source_readonly_plan.json'), 'new_iso_or_exe_generated': False, 'game_launched': False, 'runtime_tested': False, 'files': {str(path): production.sha(path) for path in [proposals_file, WORK / 'production_script_archive_20261204_r3/archive_validation.json', ROOT / 'original_title_preservation.json', ROOT / 'PARAM.SFO', POLICY, ISO_TOOLS / 'build_install_candidate.py', ISO_TOOLS / 'relocate_install_iso.py', WORK / 'packaging/build_gui_exe.py', WORK / 'packaging/miyako_iso_patcher.py']}}
    production.write_json(REPORT, report)
    if production.read_json(REPORT) != report:
        raise ValueError('Title metadata verification report readback differs')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
