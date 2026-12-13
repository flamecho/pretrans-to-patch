from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = '0100F7700CB82000'
TITLE_NAME = '遙かなる時空の中で6 DX'
MEMBERS = (('DATA_ORG.BIN', 'atmosphere/contents/0100F7700CB82000/romfs/DATA_ORG.BIN'), ('DATA_PK.BIN', 'atmosphere/contents/0100F7700CB82000/romfs/DATA_PK.BIN'), ('DATA_CMN.BIN', 'atmosphere/contents/0100F7700CB82000/romfs/DATA_CMN.BIN'))

def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()

def readme(version: str, story_translated: int, source_messages: int, capacity_skipped: int, macro_skipped: int, name_capacity_skipped: int, name_unmatched: int, name_prefix_skipped: int) -> str:
    return f"{TITLE_NAME} 简体中文 Atmosphere 测试补丁 {version}\n\n平台：Nintendo Switch 日版\n标题 ID：{TITLE_ID}{_ptp_config.value('text_data_e02c12780a')}{TITLE_ID}。\n\nEden 安装：先完全退出游戏。在 Eden 的 load/{TITLE_ID} 下，为本补丁单独建立一个文件夹，并将压缩包内 atmosphere/contents/{TITLE_ID}{_ptp_config.value('text_data_aa6c8c6cb1')}{source_messages:,} 条脚本显示文本，当前写入 {story_translated:,} 条；容量未容纳 {capacity_skipped:,} 条，动态姓名对齐未完成 {macro_skipped:,} 条，名称/标题超长 {name_capacity_skipped:,} 条、缺译 {name_unmatched:,} 条、格式前缀未审核 {name_prefix_skipped:,}{_ptp_config.value('text_data_fd7af98911')}"

def main() -> int:
    parser = argparse.ArgumentParser(description='Package a verified Haruka 6 DX Atmosphere patch.')
    parser.add_argument('--version', default='v0.2.3')
    parser.add_argument('--previous-version', default='v0.2.2')
    parser.add_argument('--work', type=Path, default=ROOT / _ptp_config.value('input_3a7b65ca80'))
    parser.add_argument('--candidate', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--verification', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    candidate = args.candidate or args.work / 'candidate' / 'romfs'
    report_path = args.report or args.work / 'patch_report.json'
    verification_path = args.verification or args.work / 'static_verification.json'
    patch_report = json.loads(report_path.read_text(encoding='utf-8'))
    verification = json.loads(verification_path.read_text(encoding='utf-8'))
    if verification.get('runtime_tested') is not False:
        raise ValueError('verification must not claim runtime testing')
    if not patch_report.get('script_coverage', {}).get('complete'):
        raise ValueError(('script-visible translations are incomplete', patch_report.get('script_coverage')))
    story_translated = sum((patch_report['files'][filename]['story']['translated'] for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    capacity_skipped = sum((patch_report['files'][filename]['story'].get('control_flow_capacity_skipped', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    name_capacity_skipped = sum((patch_report['files'][filename]['name_table'].get('too_long', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    name_unmatched = sum((patch_report['files'][filename]['name_table'].get('unmatched', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    name_prefix_skipped = sum((patch_report['files'][filename]['name_table'].get('skipped_prefix_or_format', 0) for filename in ('DATA_ORG.BIN', 'DATA_PK.BIN')))
    macro_skipped = patch_report.get('script_coverage', {}).get('macro_alignment_skips', 0)
    if capacity_skipped or macro_skipped or name_capacity_skipped or name_unmatched or name_prefix_skipped:
        raise ValueError(('visible text remains untranslated', capacity_skipped, macro_skipped, name_capacity_skipped, name_unmatched, name_prefix_skipped))
    if verification.get('story', {}).get('ledger_rows') != story_translated:
        raise ValueError('story verification count does not match the candidate')
    if not verification.get('story', {}).get('native_variables_preserved'):
        raise ValueError('native variable verification failed')
    if not verification.get('story', {}).get('control_flow_and_numeric_data_preserved'):
        raise ValueError('story control-flow or numeric-data verification failed')
    if not verification.get('story', {}).get('per_entry_script_lengths_unchanged'):
        raise ValueError('script entry lengths changed')
    if not verification.get('story', {}).get('text_width_limits_verified'):
        raise ValueError('dialogue or dictionary text-width verification failed')
    if verification.get('story', {}).get('surface_max_width_cells') != patch_report.get('text_layout', {}).get('surface_max_width_cells'):
        raise ValueError('per-surface line-width limits differ from the build report')
    if verification.get('native_button_symbols', {}).get('cp932_roundtrip_preserved') is not True:
        raise ValueError('native button icon mappings were not preserved')
    expected_carriers = patch_report.get('font', {}).get('carrier_character_count')
    if verification.get('font', {}).get('carrier_characters') != expected_carriers:
        raise ValueError('font verification count differs from candidate mapping')
    if verification.get('font', {}).get('carrier_glyph_indices') != expected_carriers:
        raise ValueError('native CP932 font slot verification failed')
    output_dir = Path(_ptp_config.value('input_393e75d2a9'))
    output = args.output or output_dir / f'Haruka6DX_zhCN_{args.version}_Atmosphere.zip'
    output.parent.mkdir(parents=True, exist_ok=True)
    source_messages = patch_report.get('script_coverage', {}).get('source_messages', story_translated)
    readme_payload = readme(args.version, story_translated, source_messages, capacity_skipped, macro_skipped, name_capacity_skipped, name_unmatched, name_prefix_skipped).encode('utf-8')
    payloads = [('README_info.txt', readme_payload, None)]
    for filename, archive_path in MEMBERS:
        path = candidate / filename
        expected = patch_report['files'].get(filename, {}).get('sha256')
        if filename == 'DATA_CMN.BIN':
            expected = patch_report['common_archive']['sha256']
        actual = file_sha256(path)
        if actual != expected:
            raise ValueError((filename, 'candidate hash mismatch', actual, expected))
        payloads.append((archive_path, path, actual))
    manifest_members = []
    with tempfile.NamedTemporaryFile(prefix=output.name + '.', suffix='.partial', dir=output.parent, delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        with zipfile.ZipFile(temporary_path, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
            archive.writestr('README_info.txt', readme_payload)
            info = archive.getinfo('README_info.txt')
            manifest_members.append({'path': info.filename, 'bytes': info.file_size, 'compressed_bytes': info.compress_size, 'sha256': hashlib.sha256(readme_payload).hexdigest(), 'crc32': f'{info.CRC:08x}'})
            for archive_path, source_path, expected_sha in payloads[1:]:
                with source_path.open('rb') as source, archive.open(archive_path, 'w', force_zip64=True) as destination:
                    for chunk in iter(lambda: source.read(8 << 20), b''):
                        destination.write(chunk)
                info = archive.getinfo(archive_path)
                manifest_members.append({'path': info.filename, 'bytes': info.file_size, 'compressed_bytes': info.compress_size, 'sha256': expected_sha, 'crc32': f'{info.CRC:08x}'})
        temporary_path.replace(output)
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
    try:
        manifest_path = output.relative_to(ROOT).as_posix()
    except ValueError:
        manifest_path = str(output)
    manifest = {'release_version': args.version, 'previous_version': args.previous_version, 'title_id': TITLE_ID, 'effective_game_version': '1.0.1', 'patch_type': 'Atmosphere LayeredFS candidate', 'zip': {'path': manifest_path, 'bytes': output.stat().st_size, 'sha256': file_sha256(output), 'members': manifest_members}, 'static_verification': verification, 'runtime_tested': False}
    (output.parent / f'Haruka6DX_zhCN_{args.version}_release.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (output.parent / f'Haruka6DX_zhCN_{args.version}_README.txt').write_bytes(readme_payload)
    print('PACKAGED', output, output.stat().st_size, manifest['zip']['sha256'], flush=True)
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
