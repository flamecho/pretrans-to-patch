"""Build and read back the three-file manual overlay for GrimmDC."""
import _ptp_source_config_2defc25e90 as _ptp_config
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile
from build_embedded_font_exe import BASE_PAYLOAD, FAMILY, LICENSE_HASH, STAGE, built_font, sha
SOURCE = Path(_ptp_config.value('input_6ce2a7aa9a'))
RELEASES = Path(_ptp_config.value('input_2e0fd762c3'))
PREFIX = '絶対迷宮グリム_DC_PC_简体中文直覆盖补丁_20261207_'
ZIP_PREFIX = 'GrimmDC_PC_简体中文直覆盖补丁_20261207_'
PREVIOUS = RELEASES / (PREFIX + 'v2') / (ZIP_PREFIX + 'v2.zip')
RELEASE = RELEASES / (PREFIX + 'v3')
ZIP = RELEASE / (ZIP_PREFIX + 'v3.zip')
SOURCE_HASHES = {'grimmDC.exe': 'da3d8da3dc602ece81d86826a61b41cdcaa86f33b57fe6a48700f0868a3f6d25', 'system/exec.dat': '88bece26fc65a5cd56426263e83212a3a89a9e7239b50a4457ed1eb4a36f54eb', 'malie.ini': '144a5cb85a16dcacc9a7f9c9fde3cc965dd14edf74980b5d0f133eafd324cf31'}
OLD_INI_HASH = 'f7e8f3999acf96dcc9ad45fdfc7cb077490e1661ce3cbf9a3afe72746b3063a6'
TRANSLATED_EXEC_HASH = '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356'
VERIFICATION = STAGE / 'exe-verification.json'

def file_hashes(root, paths):
    return {name: sha((root / name).read_bytes()) for name in paths}

def verify_overlay(archive, payload_hashes):
    assert file_hashes(SOURCE, SOURCE_HASHES) == SOURCE_HASHES
    with TemporaryDirectory(prefix='grimmdc-overlay-check-') as tmp:
        game = Path(tmp) / '游戏目录 – GrimmDC'
        backup = Path(tmp) / 'backup'
        for name in SOURCE_HASHES:
            for root in (game, backup):
                destination = root / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                copyfile(SOURCE / name, destination)
        with ZipFile(archive) as bundle:
            names = bundle.namelist()
            assert len(names) == len(payload_hashes) and set(names) == set(payload_hashes)
            assert bundle.testzip() is None
            assert {name: sha(bundle.read(name)) for name in names} == payload_hashes
            bundle.extractall(game)
        assert {p.relative_to(game).as_posix() for p in game.rglob('*') if p.is_file()} == set(payload_hashes)
        assert file_hashes(game, payload_hashes) == payload_hashes
        for name in SOURCE_HASHES:
            copyfile(backup / name, game / name)
        assert file_hashes(game, SOURCE_HASHES) == SOURCE_HASHES
    assert file_hashes(SOURCE, SOURCE_HASHES) == SOURCE_HASHES

def main():
    verification = json.loads(VERIFICATION.read_text(encoding='utf-8-sig'))
    _, font = built_font()
    assert verification['embedded_font_sha256'] == font['font_sha256']
    assert verification['font_family_selected'] == FAMILY and verification['missing_characters'] == []
    assert verification['font_api_succeeded_in_isolated_test'] and verification['x86_handoff_both_api_results_passed']
    assert sha(PREVIOUS.read_bytes()) == '159520ab97bf8d84e5687d3a0045fe8b3c352dc8f446b2ded592084c28fcbb47'
    with ZipFile(PREVIOUS) as previous:
        ini = previous.read('malie.ini')
        payload = {'grimmDC.exe': (STAGE / 'grimmDC.exe').read_bytes(), 'system/exec.dat': previous.read('system/exec.dat')}
    assert sha(ini) == OLD_INI_HASH
    old_font_setting = 'SystemFont=GrimmDC Source Han Sans SC\r\n'.encode('utf-16-le')
    new_font_setting = f'SystemFont={FAMILY}\r\n'.encode('utf-16-le')
    assert ini.count(old_font_setting) == 1
    payload['malie.ini'] = ini.replace(old_font_setting, new_font_setting)
    payload_hashes = {name: sha(blob) for name, blob in payload.items()}
    assert payload_hashes['grimmDC.exe'] == verification['exe_sha256']
    assert payload_hashes['system/exec.dat'] == TRANSLATED_EXEC_HASH
    license_text = (BASE_PAYLOAD / 'fonts' / 'OFL-1.1.txt').read_bytes()
    assert sha(license_text) == LICENSE_HASH
    with TemporaryDirectory(prefix='grimmdc-overlay-build-') as tmp:
        archive = Path(tmp) / ZIP.name
        with ZipFile(archive, 'x', compression=ZIP_DEFLATED, compresslevel=9) as bundle:
            for name, blob in payload.items():
                bundle.writestr(name, blob)
        verify_overlay(archive, payload_hashes)
        RELEASE.mkdir()
        with ZIP.open('xb') as output:
            output.write(archive.read_bytes())
        assert sha(ZIP.read_bytes()) == sha(archive.read_bytes())
    report = {'version': '2026-12-07-v3', 'zip': str(ZIP), 'zip_bytes': ZIP.stat().st_size, 'zip_sha256': sha(ZIP.read_bytes()), 'supported_original_sha256': SOURCE_HASHES, 'payload': {name: {'sha256': payload_hashes[name], 'bytes': len(blob)} for name, blob in payload.items()}, 'embedded_font_sha256': font['font_sha256'], 'embedded_font_family': FAMILY, 'font_coverage': verification, 'font_license_sha256': LICENSE_HASH, 'verified': ['ZIP CRCs and exact unique paths', 'SHA-256 of every member', 'overlay and restoration against supported original files'], 'game_launched': False, 'runtime_tested': False}
    (RELEASE / 'manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (RELEASE / 'SHA256SUMS.txt').write_text(''.join((f'{value}  {name}\n' for name, value in payload_hashes.items())), encoding='utf-8')
    (RELEASE / '思源黑体授权_OFL-1.1.txt').write_bytes(license_text)
    (RELEASE / '直覆盖安装说明.txt').write_text(_ptp_config.value('text_data_cfad46851a'), encoding='utf-8-sig')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
