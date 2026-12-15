"""Versioned manual Atmosphere overlay, notices, identity lock and durable evidence."""
import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import sys
import json
import shutil
import hashlib
import zipfile
from datetime import datetime, timezone, timedelta
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from build_font_preview import FACES
from progress import log
STAGE = WORK / 'release_stage'
REPORT = WORK.parent / '解析报告/Yamiiro_NS_20261205'
OUTPUT = Path(_ptp_config.value('input_e7192c21ef'))
VERSION = '1.1.0'
TITLE = '010024F024250000'

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def refresh_stage():
    root = STAGE / f'atmosphere/contents/{TITLE}/romfs'
    root.mkdir(parents=True, exist_ok=True)
    for name in ('SCRIPT.PAK', 'PARAM.PAK'):
        shutil.copy2(WORK / 'scripts_ready' / name, root / name)
    fonts = root / 'font_switch_1920'
    fonts.mkdir(exist_ok=True)
    for source in (WORK / 'fonts_ready').glob('*.PAK'):
        shutil.copy2(source, fonts / source.name)
    ips, = (WORK / 'native_ready').glob('*.ips')
    target = STAGE / 'atmosphere/exefs_patches/Yamiiro_zh_110' / ips.name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ips, target)

def write_release():
    verification = json.loads((WORK / 'prepackage_verification.json').read_text('utf-8'))
    identity = json.loads((WORK / 'source_identity.json').read_text('utf-8'))
    intake = json.loads((WORK / 'intake.json').read_text('utf-8'))
    assert sha(Path(intake['baseline_zip'])) == intake['baseline_zip_sha256']
    payloads = sorted((STAGE / 'atmosphere').rglob('*'))
    payloads = [p for p in payloads if p.is_file()]
    assert len(payloads) == 9 and sum((p.suffix == '.ips' for p in payloads)) == 1
    notice = STAGE / '说明与许可'
    notice.mkdir(exist_ok=True)
    shutil.copy2(WORK / 'database/说明.txt', notice / '译库原始说明.txt')
    shutil.copy2(WORK / 'database/LICENSE', notice / '译库原始LICENSE.txt')
    shared = WORK.parent / 'resources/fonts'
    for folder, label in [('source-han-sans', '思源黑体'), ('source-han-serif', '思源宋体'), ('chill-round-v3.200', '寒蝉全圆体')]:
        shutil.copy2(shared / folder / 'LICENSE.txt', notice / f'{label}_LICENSE.txt')
    font_sources = []
    for face, spec in FACES.items():
        source = Path(spec['font'])
        font_sources.append({'native_face': face, 'label': spec['label'], 'source_filename': source.name, 'source_sha256': sha(source), 'raster_parameters': {k: v for k, v in spec.items() if k not in ('font', 'label')}})
    (notice / '字体来源与参数.json').write_text(json.dumps({'faces': font_sources, 'upstream': ['https://github.com/adobe-fonts/source-han-sans', 'https://github.com/adobe-fonts/source-han-serif', 'https://github.com/Warren2060/ChillRound'], 'licenses': '各字体随附SIL Open Font License；原始字体保存在共享fonts目录。', 'approval': json.loads((WORK / 'font_approval.json').read_text('utf-8')), 'coverage': verification['fonts']}, ensure_ascii=False, indent=2), encoding='utf-8')
    build = identity['build_id']
    text = f"《闇色の魔珠》Nintendo Switch 简体中文补译与排版补丁 v{VERSION}\n制作日期：2026-12-05\n状态：已完成静态验证，待游戏画面验收（runtime_tested: false）。\n\n支持版本\nTitle ID：{TITLE}\nBuild ID：{build}\n原版main SHA-256：{identity['main_sha256']}{_ptp_config.value('text_data_ca9885cef3')}{TITLE} 下8个RomFS文件，以及\n   exefs_patches/Yamiiro_zh_110/{build}{_ptp_config.value('text_data_b58c5b1957')}"
    (STAGE / '安装与说明.txt').write_text(text, encoding='utf-8')
    (STAGE / '静态验证摘要.json').write_text(json.dumps({k: v for k, v in verification.items() if k != 'required_characters'}, ensure_ascii=False, indent=2), encoding='utf-8')
    manifest = {'game': '闇色の魔珠', 'platform': 'Nintendo Switch', 'version': VERSION, 'release_date': '2026-12-05', 'status': 'static_verified_runtime_pending', 'runtime_tested': False, 'title_id': TITLE, 'build_id': build, 'supported_main_sha256': identity['main_sha256'], 'supported_originals': identity['resources'], 'baseline_release_sha256': intake['baseline_zip_sha256'], 'deployment': 'manual_atmosphere_overlay', 'payloads': [{'path': p.relative_to(STAGE).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in payloads]}
    (STAGE / 'patch_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    all_files = sorted((p for p in STAGE.rglob('*') if p.is_file() and p.name != 'SHA256SUMS.txt'))
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{sha(p)}  {p.relative_to(STAGE).as_posix()}\n' for p in all_files)), encoding='utf-8')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    release = OUTPUT / '[NS-JP]闇色の魔珠_v1.1.0_简体中文补译排版补丁_20261205.zip'
    assert not release.exists(), f'Preserve existing release: {release}'
    with zipfile.ZipFile(release, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((p for p in STAGE.rglob('*') if p.is_file())):
            archive.write(path, path.relative_to(STAGE).as_posix())
    record = {'path': str(release), 'bytes': release.stat().st_size, 'sha256': sha(release), 'runtime_tested': False, 'verification_status': 'awaiting_independent_zip_readback'}
    (WORK / 'release_record.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    log(f'新版v{VERSION}补丁已生成，正进行ZIP最终回读；旧版SHA-256复核未变。')
    print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    if '--refresh-stage' in sys.argv:
        refresh_stage()
    else:
        write_release()
