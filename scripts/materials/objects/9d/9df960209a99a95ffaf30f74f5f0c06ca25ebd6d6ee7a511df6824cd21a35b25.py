"""Create and verify a compact, title-specific archive before workspace recycling."""
from __future__ import annotations
import _ptp_source_config_11c317c3c7 as _ptp_config
import gzip
import hashlib
import json
import argparse
from pathlib import Path
import shutil
import zipfile
CASE = Path(__file__).resolve().parents[1]
SKILL = CASE.parents[2]
ROOT = Path(_ptp_config.value('input_8076d7d6fc'))
REPORT = ROOT / '解析报告/[NS-JP]猛獣使いと王子様_补译字体排版_20261205'
WORK = ROOT / _ptp_config.value('input_af9665c8fa')
FONT_DIR = ROOT / 'resources/fonts/MoujuFlowerSnow_candidates_20261205'
RELEASE = Path(_ptp_config.value('input_3fb72c5921'))
BASELINE = Path(_ptp_config.value('input_9ffe47f1ac'))

def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 << 20), b''):
            digest.update(block)
    return digest.hexdigest()

def json_load(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))

def copy(source: Path, relative: str) -> Path:
    target = CASE / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    assert source.is_file() and (not target.exists()), (source, target)
    shutil.copy2(source, target)
    assert target.stat().st_size == source.stat().st_size and sha(target) == sha(source)
    return target

def copy_json(source: Path, relative: str, compressed: bool=False) -> Path:
    if not compressed:
        return copy(source, relative)
    target = CASE / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    assert source.is_file() and (not target.exists())
    with source.open('rb') as src, target.open('xb') as raw:
        with gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0, compresslevel=9) as out:
            shutil.copyfileobj(src, out, 8 << 20)
    with gzip.open(target, 'rb') as stream:
        assert stream.read() == source.read_bytes()
    return target

def refresh_manifest():
    manifest_path = CASE / 'case-evidence-manifest.json'
    entries = []
    for path in sorted((p for p in CASE.rglob('*') if p.is_file() and p != manifest_path and ('__pycache__' not in p.relative_to(CASE).parts) and (p.suffix != '.pyc'))):
        entries.append({'path': path.relative_to(CASE).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)})
    manifest = {'status': 'ARCHIVE_HASH_VERIFIED', 'file_count': len(entries), 'bytes': sum((item['bytes'] for item in entries)), 'entries': entries}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for entry in entries:
        path = CASE / entry['path']
        assert path.stat().st_size == entry['bytes'] and sha(path) == entry['sha256']
        if path.suffix == '.gz':
            with gzip.open(path, 'rb') as stream:
                json.loads(stream.read().decode('utf-8'))
    print(json.dumps({'status': manifest['status'], 'files': len(entries), 'bytes': manifest['bytes'], 'manifest_sha256': sha(manifest_path)}, ensure_ascii=False, indent=2))

def main():
    assert not (CASE / 'case-evidence-manifest.json').exists()
    assert sha(RELEASE) == 'd2fc10890b93b9290add33d3753a335ae795390207dad0b88500fed13adc7f8a'
    assert sha(BASELINE) == '73507697f35121223cffd0083e7b5f1cbad6194da4aa809ffdc25555327a93fe'
    final_check = json_load(REPORT / '最终交付独立核验.json')
    assert final_check['artifact']['sha256'] == sha(RELEASE)
    assert final_check['status'] == 'PASS' and final_check['runtime_tested'] is False
    source_snapshot = REPORT / '本作工具快照'
    source_manifest = json_load(source_snapshot / '文件哈希.json')
    for relative, expected in source_manifest.items():
        source = source_snapshot / relative
        assert source.is_file() and sha(source) == expected, source
        copy(source, 'sources/' + relative)
    copy(source_snapshot / '文件哈希.json', 'sources/文件哈希.json')
    evidence = [(REPORT / '输入与字库资源核对.json', 'evidence/input-and-source-identity.json', False), (REPORT / '文本结构与译库初查.json', 'evidence/translation-provenance.json.gz', True), (REPORT / '原生命令注册映射.json', 'evidence/native-command-map.json', False), (REPORT / '窗口坐标与排字坐标_原生核验.json', 'evidence/native-coordinate-proof.json', False), (REPORT / '最终断点人工复核.json', 'evidence/reviewed-cuts.json', False), (REPORT / '最终交付独立核验.json', 'evidence/final-zip-verification.json', False), (REPORT / '用户验收记录_v1.0.1.json', 'evidence/user-acceptance.json', False), (REPORT / '交付文件清单.json', 'evidence/delivery-file-index.json', False), (REPORT / '交付包资源独立排版核验.json', 'evidence/final-resource-layout-audit.json.gz', True), (REPORT / '交付包字库原生查找核验.json', 'evidence/final-font-lookup.json', False), (REPORT / 'CPK重建与未改成员核验.json', 'evidence/cpk-rebuild-audit.json.gz', True), (REPORT / '正文排版回写核验.json', 'evidence/script-inverse-summary.json', False), (REPORT / '正文回写精确清单.json', 'evidence/script-inverse-manifest.json.gz', True), (REPORT / '固定表软行修改清单.json', 'evidence/fixed-table-edit-ledger.json.gz', True), (REPORT / '原生补译与来源.json', 'evidence/native-text-supplements.json', False), (WORK / 'final/font_report.json', 'evidence/native-font-build-ledger.json.gz', True), (FONT_DIR / 'font_manifest.json', 'evidence/font-source-manifest.json', False), (FONT_DIR / '来源与授权.md', 'evidence/font-source-and-license-notice.md', False)]
    for source, relative, compressed in evidence:
        copy_json(source, relative, compressed)
    copy(FONT_DIR / 'ChillRound_LICENSE.txt', 'licenses/ChillRound_LICENSE.txt')
    with zipfile.ZipFile(Path(_ptp_config.value('input_5ee86986f0'))) as package:
        license_name = next((name for name in package.namelist() if name.lower() == 'license'))
        data = package.read(license_name)
    target = CASE / 'licenses/translation-source_LICENSE.txt'
    target.write_bytes(data)
    preview_names = ['十字对比_advfont1_20261205.png', '十字对比_msgfont_20261205.png', '十字对比_sysfont_寒蝉全圆Bold700_r2_20261205.png', '完整字库_补字与标点回读.png']
    for name in preview_names:
        copy(REPORT / name, 'previews/' + name)
    release_info = {'user_acceptance': {'status': 'accepted', 'date': '2026-12-05'}, 'runtime_tested_by_agent': False, 'accepted_release': {'path': str(RELEASE), 'bytes': RELEASE.stat().st_size, 'sha256': sha(RELEASE)}, 'preserved_baseline': {'path': str(BASELINE), 'bytes': BASELINE.stat().st_size, 'sha256': sha(BASELINE)}, 'protected_game_image_copied': False, 'protected_source_database_copied': False, 'full_font_binaries_copied': False, 'font_binary_location': str(FONT_DIR), 'durable_project_report': str(REPORT)}
    (CASE / 'release-identity.json').write_text(json.dumps(release_info, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    refresh_manifest()
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--refresh-manifest', action='store_true')
    args = parser.parse_args()
    refresh_manifest() if args.refresh_manifest else main()
