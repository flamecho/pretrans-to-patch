"""Stage a version-locked manual PSV rePatch overlay; never touch a game install."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import zipfile
ROOT = Path(__file__).resolve().parent
FONTS = Path(_ptp_config.value('input_c2a1201a0f'))
OUTPUT = Path(_ptp_config.value('input_8277bd7527'))
TITLE_ID = 'PCSG00580'
NAME = '新装版 魔法使いとご主人様_简体中文补丁_20261205'
STAGE = ROOT / 'build/release_20261205'
RUNTIME_PATHS = ['eboot.bin'] + [f'DATA/{p}.{ext}' for p in ('KS', 'CSV', 'GOF') for ext in ('QPI', 'QPK')]

def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            hasher.update(chunk)
    return hasher.hexdigest()

def load(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def stage():
    assert not STAGE.exists(), 'Release stage already exists; inspect before choosing another directory'
    resource = load('analysis/final-resource-independent-verification.json')
    font = load('analysis/final-staged-font-verification.json')
    native = load('analysis/final-staged-eboot-verification.json')
    layout = load('analysis/layout-final-summary.json')
    assert resource['valid'] and font['all_180_approved_samples_byte_exact'] and native['verified']
    assert layout['frozen_text_equal'] and layout['native_geometry_passed']
    assert digest(ROOT / 'analysis/translations-wrapped.json') == resource['translation_ledger_sha256'] == layout['wrapped_sha256']
    original = load('analysis/source_manifest.json')
    for record in original:
        source = ROOT / 'source' / record['path']
        assert source.stat().st_size == record['size'] and digest(source) == record['sha256']
    payload = STAGE / f'rePatch/{TITLE_ID}'
    docs = STAGE / '说明与校验'
    licenses = docs / '许可证'
    licenses.mkdir(parents=True)
    for name in RUNTIME_PATHS:
        target = payload / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / 'build' / name, target)
    assert sorted((p.relative_to(payload).as_posix() for p in payload.rglob('*') if p.is_file())) == sorted(RUNTIME_PATHS)
    for name in ('LICENSE-SourceHanSans.txt', 'LICENSE-SourceHanSerif.txt', 'LICENSE-ResourceHanRounded-LICENSE.txt', 'LICENSE-LXGWWenKai.txt'):
        shutil.copy2(FONTS / name, licenses / name)
    shutil.copy2(ROOT / 'analysis/translation_LICENSE', licenses / '译库_CC-BY-NC-ND-4.0.txt')
    shutil.copy2(ROOT / 'analysis/translation_说明.txt', licenses / '译库原说明.txt')
    dump(docs / '支持的原版文件_SHA256.json', {'title_id': TITLE_ID, 'app_ver': '01.00', 'sfo_version': '01.02', 'original_title': '新装版魔法使いとご主人様～Wizard and The Master～', 'source_archive': 'PCSG00580.zip', 'selected_source_files': original, 'scope': 'Exact supplied base application only. No separate installed update was supplied or verified.'})
    approval = load('analysis/font-approval.json')
    dump(docs / '字体与译文来源.json', _ptp_config.value('text_mapping_9d147d9671'))
    static = _ptp_config.value('text_mapping_5f5860b533')
    dump(docs / '静态验证摘要.json', static)
    if (ROOT / 'analysis/trophy-translation-reference.tsv').exists():
        shutil.copy2(ROOT / 'analysis/trophy-translation-reference.tsv', docs / '系统奖杯中文对照_不修改游戏.tsv')
    if (ROOT / 'analysis/trophy-scope-audit.json').exists():
        shutil.copy2(ROOT / 'analysis/trophy-scope-audit.json', docs / '系统奖杯保留原文说明.json')
    readme = _ptp_config.value('text_data_861587fd26')
    (STAGE / '使用说明.txt').write_text(readme, encoding='utf-8-sig')
    entries = []
    for path in sorted(STAGE.rglob('*')):
        if path.is_file():
            rel = path.relative_to(STAGE).as_posix()
            entries.append({'path': rel, 'size': path.stat().st_size, 'sha256': digest(path), 'role': 'runtime_overlay' if rel.startswith('rePatch/') else 'documentation_or_license'})
    manifest = {'schema': 1, 'game': '新装版 魔法使いとご主人様', 'title_id': TITLE_ID, 'date': '2026-12-05', 'platform': 'PSV', 'deployment': 'hardware_rePatch_manual_overlay', 'runtime_tested': False, 'bootability_verified': False, 'runtime_files': [f'rePatch/{TITLE_ID}/{name}' for name in RUNTIME_PATHS], 'files': entries}
    dump(STAGE / 'manifest.json', manifest)
    print(json.dumps({'stage': str(STAGE), 'runtime_files': len(RUNTIME_PATHS), 'manifest_files': len(entries)}, ensure_ascii=False))

def archive():
    assert STAGE.is_dir()
    target = OUTPUT / (NAME + '.zip')
    assert not target.exists(), 'Never overwrite a release ZIP'
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(STAGE.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(STAGE).as_posix())
    record = {'path': str(target), 'size': target.stat().st_size, 'sha256': digest(target), 'runtime_tested': False, 'bootability_verified': False}
    dump(ROOT / 'analysis/release-artifact.json', record)
    print(json.dumps(record, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=('stage', 'zip'))
    args = parser.parse_args()
    (stage if args.phase == 'stage' else archive)()
