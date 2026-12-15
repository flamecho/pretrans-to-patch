"""Copy selected reference sources; never copy game payloads into the skill."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_d4671e3790 as _ptp_config
import ast
import hashlib
import json
from pathlib import Path
import shutil
from closeout import ARCHIVE, CLOSE, OUT, SKILL, WORK, now, progress, save, sha
CASE = SKILL / 'project-cases/garnet-cradle-psp-20261207'
SOURCES = {'patcher': ['revision_v1_2/PatchEngine.cs', 'revision_v1_2/PatcherReferenceGui.cs', 'revision_v1_2/build.ps1', 'revision_v1_2/GuiHarness.cs', 'revision_v1_2/test_release.py', 'revision_v1_2/publish_reference_gui.py', 'revision_v1_1/build_member_delta.py', 'revision_v1_1/test_member_installer.py'], 'font': ['raster_smooth_v7.py', 'smooth_palette_v7.py', 'garnet_font.py', 'native_font_check.py', 'full_font.py', 'verify_full_font.py', 'build_reselect_preview_v7.py'], 'text': ['script_native.py', 'rewrite_scripts.py', 'verify_final_scripts.py', 'prepare_layout.py', 'restore_controls.py']}
PROOFS = ['intake/summary.json', 'build/final_script_readback.json', 'build/native_full_font_verification.json', 'build/crypto_readback_proof.json', 'build/iso_delta_proof.json', 'build/release_verification.json', 'font_coverage_v7.json', 'smooth_palette_native_proof_v7.json', 'build_v1_2/reference_release_tests.json', 'build_v1_2/reference_gui_preview.json', 'build_v1_2/reference_gui_success.json', 'build_v1_2/reference_gui_failure.json', 'build_v1_2/reference_gui_entrypoint.json', 'build_v1_2/reference_source_compilation.json', 'build_v1_2/reference_delivery_verification.json']

def copy_verified(source, dest, rows):
    assert source.is_file(), source
    assert not dest.exists(), f'Existing snapshot: inspect before retry: {dest}'
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)
    assert sha(source) == sha(dest)
    rows.append(dict(source=str(source), archived=dest.relative_to(CASE).as_posix(), bytes=dest.stat().st_size, sha256=sha(dest)))

def modify(relative, old, new):
    p = SKILL / relative
    text = p.read_text('utf-8-sig')
    assert text.count(old) == 1, (relative, 'target missing or ambiguous')
    backup = ARCHIVE / 'skill_before_changes' / relative
    assert not backup.exists(), 'Do not replay a finished modification'
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, backup)
    assert p.read_text('utf-8-sig') == text, 'Concurrent shared-skill edit; re-inspect'
    updated = text.replace(old, new, 1)
    p.write_text(updated, 'utf-8')
    return dict(path=str(p), before_sha256=sha(backup), after_sha256=sha(p))

def main():
    rows = []
    for group, files in SOURCES.items():
        for relative in files:
            source = WORK / relative
            if source.suffix == '.py':
                ast.parse(source.read_text('utf-8-sig'), filename=str(source))
            copy_verified(source, CASE / 'sources' / group / source.name, rows)
    for relative in PROOFS:
        source = WORK / relative
        json.loads(source.read_text('utf-8-sig'))
        copy_verified(source, CASE / 'evidence' / relative, rows)
    for filename in ['字体重选与顺滑描边_白底十字对比_v7.png', '字体重选与顺滑描边_核验_v7.json', '字体重选与顺滑描边_说明_v7.md', 'GarnetCradle_简洁工具预览.png']:
        copy_verified(OUT / filename, CASE / 'evidence/approved-previews' / filename, rows)
    for filename in ['来源与校验_v7.json', 'GenRyu_README.md', 'GenRyu_SIL_Open_Font_License_1.1.txt']:
        source = Path(_ptp_config.value('input_4413fd503d')) / filename
        copy_verified(source, CASE / 'evidence/font-provenance' / filename, rows)
    save(CASE / 'snapshot_manifest.json', dict(created_at=now(), title='ULJM05858', reference_only=True, reusable_template=False, game_payloads_included=False, source_private_archive=str(ARCHIVE), files=rows))
    changed = []
    old = '- **Required for PSP ISO patch delivery:**'
    new = "- For growing PSP members, separate primary/Joliet copies or sealed-ZIP Windows rebuild checks, read [conditional growth and release validation](references/psp-growing-members-and-release-validation.md). The [accepted Garnet Cradle PSP case](references/cases/garnet-cradle-psp-20261207.md) keeps its font palette edits, native containers and C# snapshots title-specific; do not bypass the fixed template's equal-length guard.\n\n" + old
    changed.append(modify('SKILL.md', old, new))
    old = "The [accepted SRXFD PSP case](cases/srxfd-psp-20261207.md) retains the title's exact parameters and evidence separately."
    new = old + ' For a proven growing-member/alias extension and sealed-source rebuild checks, read [conditional growth validation](psp-growing-members-and-release-validation.md). The [Garnet case](cases/garnet-cradle-psp-20261207.md) is title-specific evidence, not a replacement for this template or its size guard.'
    changed.append(modify('references/psp-iso-patcher-template.md', old, new))
    old = 'If growth is necessary, use a separately established relocation/rebuild method; do not disable the size guard.'
    new = old + ' See [growing members and namespace aliases](psp-growing-members-and-release-validation.md) for append-after-current-end allocation, both-endian directory updates and independent whole-image ownership checks; the linked Garnet implementation remains title-specific.'
    changed.append(modify('references/psp-disc-and-patcher-workflow.md', old, new))
    old = '## Validate the complete rebuilt resources'
    new = '## When the native palette limits smoothness\n\nTreat white-fill brightness, outline thickness and edge smoothness as separate variables. If the native constructor offers too few useful edge-alpha levels, filtering the old bitmap or clearing every translucent fringe cannot recover missing palette states. First trace every active color/opacity constructor and compare the same newly rasterized mask against representative backgrounds. A palette/code change requires its own narrowly scoped approval, original-byte assertions, variant checks and native-container readback; do not globally rewrite palettes to imitate another game.\n\nFor a proven white-fill/dark-outline model, rasterize fresh fill and outer masks on a padded canvas, downsample and fit in premultiplied RGBA, then inspect decoded quantized pixels and complete bounds. Stronger fill need not imply a heavier outline; removing all partial alpha can destroy the antialias coverage being requested. The [Garnet PSP case](cases/garnet-cradle-psp-20261207.md) retains its five-level native edit and accepted font/settings separately. Reuse `scripts/_lib/palette_coverage.py` only where its palette assumptions match; do not duplicate its coverage/bounds checks.\n\n' + old
    changed.append(modify('references/palette-fixed-cell-font-rasterization.md', old, new))
    old = 'When the working archive exists, look before writing new extraction or audit code:'
    new = 'The accepted [Garnet Cradle PSP case](cases/garnet-cradle-psp-20261207.md) links to `project-cases/garnet-cradle-psp-20261207/`: historical file-relative growth/alias C# code, a working STA WinForms harness, title-specific raster/native-font/text sources, compact proofs and approved previews. These snapshots contain no game payload and retain title assumptions; use the fixed PSP template for new deliveries. The private title archive holds the full resource/translation/dependency data. See [conditional growth/build checks](psp-growing-members-and-release-validation.md) before adapting.\n\n' + old
    changed.append(modify('references/reusable-assets.md', old, new))
    save(ARCHIVE / 'skill_changes.json', dict(updated_at=now(), modified=changed, added_references=['references/psp-growing-members-and-release-validation.md', 'references/cases/garnet-cradle-psp-20261207.md'], snapshot_count=len(rows)))
    progress(f'已新增通用条件式流程和本作独立案例，归档{len(rows)}份精简源码/证据/预览/许可，并窄范围更新5处技能入口；保留既有PSP两按钮模板和等长保护。正在核验链接及归档。')
if __name__ == '__main__':
    main()
