"""Version-locked native PC manual overlay; no game launch or live installation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
import shutil
import zipfile
import sys
FILES = ['sharedassets0.assets', 'resources.assets', 'level0', 'Managed/Utage.dll', 'Managed/Assembly-CSharp.dll']
GAME_DATA = 'The_Hand_of_the_Crownbearer_Data'
STAGE = ROOT / 'build/candidate-v7' / GAME_DATA
RELEASE = ROOT / 'build/release-20261207'
OUTPUT = Path(_ptp_config.value('input_46f4a533ac'))
ZIP_NAME = '冠を持つ神の手 Unity版_简体中文补丁_20261207.zip'

def main():
    verification = load(ANALYSIS / 'resource-independent-verification.json')
    assert verification['all_checks_passed'] and (not verification['runtime_tested'])
    assert Path(verification['stage']).resolve() == STAGE.resolve()
    assert len(load(ANALYSIS / 'managed-independent-verification.v7.json')) == 2
    assert load(ANALYSIS / 'font-approval.json')['approved']
    assert not RELEASE.exists()
    RELEASE.mkdir(parents=True)
    payload = []
    for filename in FILES:
        path = f'{GAME_DATA}/{filename}'
        destination = RELEASE / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(STAGE / filename, destination)
        payload.append({'path': path, 'source_sha256': sha(DATA / filename), 'sha256': sha(destination), 'size': destination.stat().st_size, 'original_size': (DATA / filename).stat().st_size})
    dependencies = []
    for filename in ('sharedassets0.assets.resS', 'globalgamemanagers', 'globalgamemanagers.assets', 'Managed/mscorlib.dll', 'Managed/Unity.TextMeshPro.dll'):
        dependencies.append({'path': f'{GAME_DATA}/{filename}', 'sha256': sha(DATA / filename), 'size': (DATA / filename).stat().st_size})
    docs = RELEASE / '说明'
    docs.mkdir()
    for source, name in [(ANALYSIS / 'translation_说明.txt', '译库原始说明.txt'), (ANALYSIS / 'translation_LICENSE', '译库原始许可_CC-BY-NC-ND-4.0.txt'), (FONTS / 'LICENSE-ChillRound.txt', '字体许可_寒蝉全圆.txt'), (FONTS / 'LICENSE-SourceHanSans.txt', '字体许可_思源黑体.txt'), (FONTS / 'LICENSE-SourceHanSerif.txt', '字体许可_思源宋体.txt'), (FONTS / 'font-sources.json', '字体来源.json'), (ROOT / 'font_preview/font-comparison-native.png', '已确认字体十字预览.png'), (ANALYSIS / 'font-approval.json', '字体确认记录.json'), (ANALYSIS / 'resource-independent-verification.json', '资源独立验证.json'), (ANALYSIS / 'managed-independent-verification.v7.json', '程序独立验证.json'), (ANALYSIS / 'font-build-report.json', '字库构建记录.json'), (ANALYSIS / 'layout-report.json', '排版度量依据_初始.json'), (ANALYSIS / 'layout-page-review.json', '连续页排版终检.json'), (ANALYSIS / 'late-wording-corrections.json', '辞典残留修正.json'), (ANALYSIS / 'font-late-symbol-correction.json', '符号补全记录.json'), (ANALYSIS / 'display-identity-final-review.json', '显示文字与内部键核验.json')]:
        shutil.copy2(source, docs / name)
    hashes = '原版文件 SHA-256（覆盖前请确认）\n\n' + '\n'.join((f"{r['source_sha256']}  {r['path']}" for r in payload))
    hashes += '\n\n配套原版依赖（不随补丁分发，保持原版）\n\n' + '\n'.join((f"{r['sha256']}  {r['path']}" for r in dependencies)) + '\n'
    (docs / '原版文件校验.txt').write_text(hashes, encoding='utf-8-sig')
    (docs / '补丁文件校验.txt').write_text('\n'.join((f"{r['sha256']}  {r['path']}" for r in payload)) + '\n', encoding='utf-8-sig')
    wording = load(ANALYSIS / 'story-cells.prepared.json')
    supplementary = load(ANALYSIS / 'supplementary-cells.prepared.json')
    residual = {}
    import re
    for label, rows, key in [('正文与题面', wording, 'target_wording'), ('辅助表', supplementary, 'target_wording'), ('序列化界面', load(ANALYSIS / 'ui-cells.prepared.json'), 'target_wording')]:
        residual[label] = sum((bool(re.search('[ぁ-ゖァ-ヺ]', re.sub('</?[A-Za-z][A-Za-z0-9_]*(?:=[^>\\r\\n]*)?\\s*/?>', '', r[key]))) for r in rows))
    assert not any(residual.values())
    report = {'title': '冠を持つ神の手 Unity版', 'platform': 'PC', 'date': '2026-12-07', 'deployment': 'manual exact five-file overlay', 'runtime_tested': False, 'font_preview_approved': True, 'story_physical_body_cells': 40778, 'input_questions': 14, 'supplementary_prepared_fields': 9100, 'serialized_ui_modified_fields': 436, 'system_tsv_translated_entries': len(load(ANALYSIS / 'textasset-message-edits.json')), 'independently_verified_utage_cell_edits': verification['utage_physical_cells_verified'], 'translated_visible_characters': verification['font_coverage'][0]['required'], 'final_font_missing_characters': 0, 'continuous_page_groups_checked': 62, 'database': 'Provided DeepSeek-V4.1-Flash machine translation, unproofread; supplemented and obvious anomalies repaired directly, no external translation API', 'proofreading': 'Not independently proofread line-by-line; source text and corrections retained in workspace', 'preserved': 'Original game identity, voices/resources/branch targets, dynamic player-name slots, page controls, image lettering and contributor names', 'language_residual_scan': residual, 'limitations': ['Image lettering excluded by request; original name-entry kana alphabet and contributor names retained', 'No game launch, hardware or GPU rendering; boot, actual layout and all route behavior require user testing', 'Native auto-wrapping retained for dynamically expanded parameters; metrics use conservative CPU character advances, not measured Unity runtime advances', 'Existing saves may preserve earlier Japanese default names or cached settings; no save files are edited'], 'files': payload, 'original_dependencies': dependencies}
    write(docs / '制作与验证报告.json', report)
    freeze_files = ['story-cells.prepared.json', 'story-cells.layout.json', 'supplementary-cells.prepared.json', 'supplementary-layout.json', 'ui-cells.prepared.json', 'utage-cell-edits.json', 'display-localization-aliases.json', 'managed-transform-config.v7.json', 'font-build-report.json', 'font-approval.json', 'source-manifest.json', 'late-wording-corrections.json', 'layout-page-review.json', 'resource-independent-verification.json', 'managed-independent-verification.v7.json']
    freeze = {name: sha(ANALYSIS / name) for name in freeze_files}
    write(ANALYSIS / 'release-freeze.json', {'analysis_sha256': freeze, 'payload': payload, 'runtime_tested': False})
    write(docs / '构建冻结清单.json', load(ANALYSIS / 'release-freeze.json'))
    readme = _ptp_config.value('text_data_ff66891284')
    (RELEASE / '使用说明.txt').write_text(readme, encoding='utf-8-sig')
    files = [{'path': p.relative_to(RELEASE).as_posix(), 'sha256': sha(p), 'size': p.stat().st_size} for p in sorted(RELEASE.rglob('*')) if p.is_file()]
    write(RELEASE / 'manifest.json', {'game': report['title'], 'platform': 'PC', 'date': '2026-12-07', 'runtime_tested': False, 'files': files, 'runtime_payload': [r['path'] for r in payload], 'supported_originals': payload, 'original_dependencies': dependencies})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    archive = OUTPUT / ZIP_NAME
    assert not archive.exists(), 'Keep prior release intact; select a new release filename'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=7) as z:
        for file in sorted(RELEASE.rglob('*')):
            if file.is_file():
                z.write(file, file.relative_to(RELEASE).as_posix())
    result = {'path': str(archive), 'sha256': sha(archive), 'size': archive.stat().st_size, 'runtime_payload_files': len(payload), 'runtime_tested': False, 'verification_complete': False}
    write(ANALYSIS / 'release-artifact.pending-verification.json', result)
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
