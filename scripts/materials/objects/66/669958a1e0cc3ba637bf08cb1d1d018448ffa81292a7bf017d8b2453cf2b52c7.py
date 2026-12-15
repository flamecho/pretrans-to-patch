"""Build an Atmosphere LayeredFS patch for Tsukikage no Kusari: Moratorium."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
from pathlib import Path
import shutil
import struct
import sys
import tempfile
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / '_tmp_digit_py/Lib/site-packages'), str(ROOT / _ptp_config.value('input_d8b98b7dc5'))]
import build_tsukikage_patch as builder
TITLE_ID = '010076501daea000'
TITLE_NAME = '月影の鎖 -狂爛モラトリアム-'
BUILD_ID = 'a3457ef79a4c1490dfa26819cf598eb745e32c04000000000000000000000000'
SOURCE_XCI = Path(_ptp_config.value('input_cc0b66cfb8'))
DATABASE = Path(_ptp_config.value('input_f362f75ddb'))
PACKAGE_NAME = '月影の鎖_狂爛モラトリアム_简体中文补丁'
DELIVERY_DIR = Path(_ptp_config.value('input_437de4b3ed'))
WORK = ROOT / _ptp_config.value('input_c5c8e4bc94')
REFERENCE_WORK = ROOT / _ptp_config.value('input_d1b79b8aa2')
FONT_PATH = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
ROUTE_TRANSLATIONS = _ptp_config.value('route_translations_d0ef7e7a53')
SYSTEM_TEXT_TRANSLATIONS = _ptp_config.value('system_text_translations_ab2cfee1eb')
EXTRA_SPEAKERS = _ptp_config.value('extra_speakers_bdb3ea6da1')

def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()

def native_translation_maps() -> tuple[dict[int, str], dict[int, str]]:
    reference = (REFERENCE_WORK / 'main.flat').read_bytes()
    target = (WORK / 'main.flat').read_bytes()
    source_strings = builder.native_utf8_strings(reference)
    target_strings = builder.native_utf8_strings(target)
    prompt_sources = {}
    for offset, translation in builder.PROMPTS.items():
        source = source_strings.get(offset)
        assert source is not None, hex(offset)
        previous = prompt_sources.setdefault(source, translation)
        assert previous == translation, (source, previous, translation)
    ui_sources = {}
    for offset, translation in builder.NATIVE_EXTRA_TEXT.items():
        source = source_strings.get(offset)
        assert source is not None, hex(offset)
        previous = ui_sources.setdefault(source, translation)
        assert previous == translation, (source, previous, translation)
    all_sources = {**ui_sources, **prompt_sources}
    for source, translation in SYSTEM_TEXT_TRANSLATIONS.items():
        all_sources[source] = translation
        prompt_sources[source] = translation
    prompts = {}
    ui_text = {}
    for offset, source in target_strings.items():
        if source in prompt_sources:
            prompts[offset] = all_sources[source]
        if source in ui_sources:
            ui_text[offset] = all_sources[source]
    assert all((source in target_strings.values() for source in prompt_sources))
    assert all((translation == all_sources[source] for source, translation in prompt_sources.items()))
    return (prompts, ui_text)

def prompt_translations() -> dict[int, str]:
    return native_translation_maps()[0]

def build(work: Path, database: Path, output: Path, version: str, font_path: Path, source_xci: Path) -> tuple[Path, dict, dict, dict]:
    main = (work / 'exefs/main').read_bytes()
    assert main[:4] == b'NSO0'
    assert main[64:96].hex() == BUILD_ID
    builder.TITLE_ID = TITLE_ID
    builder.BUILD_ID = BUILD_ID
    builder.TITLE_NAME = TITLE_NAME
    builder.PACKAGE_NAME = PACKAGE_NAME
    builder.BASE_VERSION = 'XCI base program; identified by Title ID and ExeFS BuildID'
    builder.SOURCE_XCI_SHA256 = file_sha256(source_xci)
    builder.EXCLUDED_CONTENT = ['CERO review-only script', 'developer-only DEBUG menu']
    builder.EXPECTED_TRANSLATION_COUNTS = None
    builder.NATIVE_CODE_SIZE = struct.unpack_from('<I', main, 24)[0]
    builder.FONT_RENDER_SIZE = 38
    builder.FONT_HORIZONTAL_SHIFT = 0
    builder.NATIVE_CODE_PATCHES = {}
    builder.WRAP_WIDTH = 22.0
    builder.PROMPTS, builder.NATIVE_EXTRA_TEXT = native_translation_maps()
    builder.SPEAKER_LABELS.update(EXTRA_SPEAKERS)
    skipped_scripts = (set(builder.SKIP_SCENARIO) | {'CERO'}) - {'PRG_ROUTE'}
    original_prepare = builder.prepare_translations

    def prepare_target_translations(target_work: Path, target_database: Path):
        return original_prepare(target_work, target_database, extra_translations=ROUTE_TRANSLATIONS, skip_scenario=skipped_scripts, strict=False)
    builder.prepare_translations = prepare_target_translations
    builder.README_TEXT = f"{TITLE_NAME} 简体中文补丁 v{version}\n\n适用：Nintendo Switch 日版，Title ID {TITLE_ID}，BuildID {BUILD_ID.upper()}{_ptp_config.value('text_data_100823c41e')}{TITLE_ID} 与 atmosphere/exefs_patches/Tsukikage_zhCN。\n补丁不包含游戏本体、固件或密钥；运行前请备份存档。\n静态资源校验完成，未启动游戏，runtime_tested: false。\n"
    output.mkdir(parents=True, exist_ok=True)
    package_path = output / f'{PACKAGE_NAME}_v{version}.zip'
    assert not package_path.exists(), f'Refusing to overwrite: {package_path}'
    with tempfile.TemporaryDirectory(prefix='moratorium_build_', dir=work) as temporary_dir:
        package, manifest, counts, payload = builder.build_patch(work, database, Path(temporary_dir), version, font_path)
        assert manifest['title_id'] == TITLE_ID
        assert manifest['build_id'] == BUILD_ID
        assert manifest['source_xci_sha256'] == builder.SOURCE_XCI_SHA256
        assert manifest['script_counts']['option'] >= len(ROUTE_TRANSLATIONS)
        assert manifest['native_prompt_count'] >= 32
        shutil.move(str(package), str(package_path))
    return (package_path, manifest, counts, payload)

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=WORK)
    parser.add_argument('--database', type=Path, default=DATABASE)
    parser.add_argument('--source-xci', type=Path, default=SOURCE_XCI)
    parser.add_argument('--output', type=Path, default=DELIVERY_DIR)
    parser.add_argument('--font', type=Path, default=FONT_PATH)
    parser.add_argument('--version', default='0.1.8')
    args = parser.parse_args()
    assert args.work.is_dir()
    assert args.database.is_file()
    assert args.source_xci.is_file()
    assert args.font.is_file()
    package_path = args.output / f'{PACKAGE_NAME}_v{args.version}.zip'
    assert not package_path.exists(), f'Refusing to overwrite: {package_path}'
    package, manifest, counts, payload = build(args.work, args.database, args.output, args.version, args.font, args.source_xci)
    print({'package': str(package), 'package_bytes': package.stat().st_size, 'package_sha256': file_sha256(package), 'title_id': manifest['title_id'], 'build_id': manifest['build_id'], 'translation_counts': counts, 'payload_sha256': {name: builder.sha(blob) for name, blob in payload.items()}, 'runtime_tested': manifest['runtime_tested']})
if __name__ == '__main__':
    main()
