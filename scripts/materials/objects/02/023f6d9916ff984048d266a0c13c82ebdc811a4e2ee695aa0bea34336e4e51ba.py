"""Historical archive procedure; inputs are now recycled. Do not rerun."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import shutil
import ast
import re
import sys
ROOT = Path(_ptp_config.value('input_ec04fffb49'))
WORK = ROOT / _ptp_config.value('input_ce932e3448')
SKILL = Path(_ptp_config.value('input_ba5dfd9fb6'))
DURABLE = ROOT / '解析报告/PeriodCube_PSV_字体修订_20261203'
CLOSE = Path(__file__).parent
ARCHIVE = SKILL / 'project-cases/periodcube-font-revision-20261203'
sys.path.insert(0, str(CLOSE))
from periodcube_closeout_20261203 import record, sha, save
timestamp = datetime.now(timezone(timedelta(hours=8))).isoformat()
acceptance = dict(accepted_by_user=True, recorded_at=timestamp, user_statement='已验收。请完善 Pretrans to Patch 技能，并归档及清理本次任务产物。', approved_preview=True, agent_runtime_tested=False, distinction='User acceptance is separate from agent static/runtime verification.')
save(DURABLE / '用户验收_20261203.json', acceptance)
scripts = ['audit_inputs.py', 'audit_patched_text.py', 'coverage_candidates.py', 'measure_originals.py', 'fit_candidates.py', 'native_raster.py', 'make_approval_preview.py', 'build_full_fonts.py', 'audit_font_layout.py', 'verify_native_fonts.py', 'repack_font_container.py', 'production_common.py', 'package_font_revision.py', 'research_fonts.py', 'research_extra.py', 'fetch_ranges.py']
evidence = ['intake.json', 'input_zip_members.json', 'candidate_coverage.json', 'candidate_fit.json', 'original_sample_metrics.json', 'preview_approval_evidence.json', 'required_characters.json', 'font_build_report.json', 'advfont.ffu_exceptions.json', 'sysfont.ffu_exceptions.json', 'native_font_verification.json', 'layout_audit.json', 'cpk_repack_report.json', 'release_v1_0_1.json', 'manifest.json', '静态验证报告.json', '用户验收_20261203.json', '已确认_字体十字对比.png', '完整字库抽样.png', '正文排版回读.png']
copies = [(WORK / name, ARCHIVE / 'source' / name, 'historical title-only Python snapshot') for name in scripts]
copies += [(DURABLE / name, ARCHIVE / 'evidence' / name, 'title-only analytical evidence') for name in evidence]
copies += [(WORK / name, ARCHIVE / 'evidence' / name, 'official source download metadata') for name in ('font_downloads.json', 'font_extra_downloads.json', 'font_repository_lists.json', 'current_font_inventory.json')]
copies += [(CLOSE / '技能工具验证.json', ARCHIVE / 'evidence/技能工具验证.json', 'tests of extracted reusable helpers')]
fontroot = ROOT / 'resources/fonts'
copies += [(fontroot / 'genryu-font/SIL_Open_Font_License_1.1.txt', ARCHIVE / 'evidence/licenses/GenRyu_OFL-1.1.txt', 'font source license'), (fontroot / 'source-han-serif/LICENSE.txt', ARCHIVE / 'evidence/licenses/SourceHanSerif_OFL-1.1.txt', 'font source license')]
members = []
for source, target, role in copies:
    assert source.is_file(), source
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        assert sha(source) == sha(target), (source, target)
    else:
        shutil.copyfile(source, target)
    assert sha(source) == sha(target)
    if target.suffix == '.py':
        ast.parse(target.read_text(encoding='utf-8-sig'))
    members.append(dict(path=target.relative_to(ARCHIVE).as_posix(), size=target.stat().st_size, sha256=sha(target), role=role, source_path=str(source)))
manifest = dict(recorded_at=timestamp, scope='Compact title-bound sources and analytical evidence; no game binaries, source game scripts, fonts or keys', case_reference='references/cases/periodcube-font-revision.md', accepted_patch_sha256='b41a2a5c9dfd185be1a30b496aa9f6d09875029ddb29a6b13cabbcc646ae1779', warning='Source snapshots contain historical hardcoded paths and are reference-only. Missing old paths do not authorize reconstruction.', runtime_tested_by_agent=False, user_accepted=True, files=members)
save(ARCHIVE / 'archive-manifest.json', manifest)
save(CLOSE / '技能归档清单.json', manifest)
changed = ['SKILL.md', 'references/reusable-assets.md', 'references/stcm2l-psv-localization.md', 'references/cases/periodcube-psv.md', 'references/cases/periodcube-font-revision.md', 'references/font-replacement-workflow.md', 'scripts/_lib/uf_font.py', 'scripts/_lib/indexed_uf_raster.py', 'scripts/audit_font_cmap.py', 'scripts/test_indexed_uf_fonts.py']
for relative in changed:
    path = SKILL / relative
    assert path.is_file()
    if path.suffix == '.py':
        ast.parse(path.read_text(encoding='utf-8'))
    if path.suffix == '.md':
        for link in re.findall('\\]\\(([^)]+)\\)', path.read_text(encoding='utf-8')):
            if '://' in link or link.startswith('#'):
                continue
            target = (path.parent / link.split('#', 1)[0]).resolve()
            assert target.exists(), (relative, link)
validation = dict(status='PASS', archived_files=len(members), archived_bytes=sum((r['size'] for r in members)), all_archive_hashes_verified=True, source_syntax_valid=True, updated_markdown_links_resolved=True, files=[dict(path=r, sha256=sha(SKILL / r), bytes=(SKILL / r).stat().st_size) for r in changed], helper_validation=json.loads((CLOSE / '技能工具验证.json').read_text(encoding='utf-8')))
save(CLOSE / '技能归档验证.json', validation)
record(f"技能归档已完成：新增通用字体替换工作流、UF编解码、自然比例描边栅格、cmap覆盖及测试工具；本作专属{len(members)}项源码/证据共{validation['archived_bytes']:,}字节均已复制并核对hash，更新Markdown链接有效。用户验收单独记录，agent runtime_tested仍为false。待回收本次临时工作区。")
print(json.dumps({k: v for k, v in validation.items() if k not in ('files', 'helper_validation')}, ensure_ascii=False))
