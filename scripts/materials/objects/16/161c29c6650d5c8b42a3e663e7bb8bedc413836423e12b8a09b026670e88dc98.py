"""Construct same-content alternate ISO layouts; never launch game code."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import importlib.util
import io
import json
import sys
import pycdlib
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_dca45199e7'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    app = WORK / 'build/v1.0.1/patcher/patcher_app_v101.py'
    spec = importlib.util.spec_from_file_location('compat_patcher', app)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    payload = app.parent / 'patch.srd'
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    source = Path(intake['iso']['path'])
    folder = WORK / 'build/v1.0.1/compatibility'
    folder.mkdir(exist_ok=False)
    fixture = folder / '相同游戏文件_不同布局.iso'
    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=3, vol_ident='SOLOMON_LAYOUT_CHECK')
    directories = set()
    for record in intake['iso_members']:
        parts = record['path'].upper().split('/')[1:-1]
        for i in range(1, len(parts) + 1):
            directories.add('/' + '/'.join(parts[:i]))
    for path in sorted(directories, key=lambda s: (s.count('/'), s)):
        iso.add_directory(iso_path=path)
    handles = []
    with source.open('rb') as stream:
        for record in reversed(intake['iso_members']):
            stream.seek(record['lba'] * 2048)
            raw = stream.read(record['bytes'])
            assert len(raw) == record['bytes']
            handle = io.BytesIO(raw)
            handles.append(handle)
            iso.add_fp(handle, len(raw), iso_path=record['path'].upper() + ';1')
    iso.write(str(fixture))
    iso.close()
    for h in handles:
        h.close()
    with fixture.open('ab') as stream:
        stream.write(bytes(4096))
    with fixture.open('r+b') as stream:
        stream.seek(288)
        stream.write(b'SC-COMPATIBILITY-FIXTURE')
    before_hash = sha(fixture)
    members = module.iso_files(fixture)
    assert fixture.stat().st_size != source.stat().st_size
    assert before_hash != intake['iso']['sha256']
    assert members['/psp_game/usrdir/data.dat']['offset'] != 53680 * 2048
    result = module.apply_patch(fixture, payload=payload)
    assert Path(result['output']).name == fixture.stem + '_简体中文.iso'
    assert sha(fixture) == before_hash
    assert result['file_content_compatibility_checked'] and result['outside_patch_ranges_identical']
    sys.path.insert(0, _ptp_config.value('input_243679eed6'))
    from verify_fixed_layout import verify
    manifest, delta = module.load_payload(payload)
    ranges = [{'id': m['path'], 'offset': members[m['path'].casefold()]['offset'], 'size': m['output_size'], 'sha256': m['output_sha256']} for m in manifest['patch_members']]
    independent = verify(fixture, Path(result['output']), {'source_sha256': before_hash, 'regions': ranges})
    eboot = members['/psp_game/sysdir/eboot.bin']['offset']
    with fixture.open('r+b') as stream:
        stream.seek(eboot + 336)
        saved = stream.read(1)
        stream.seek(eboot + 336)
        stream.write(bytes([saved[0] ^ 1]))
    reject_target = folder / 'tampered_must_not_exist.iso'
    try:
        module.apply_patch(fixture, reject_target, payload=payload)
        raise AssertionError('Modified EBOOT accepted')
    except ValueError as exc:
        rejection = str(exc)
        assert 'EBOOT.BIN' in rejection
        assert not reject_target.exists()
    finally:
        with fixture.open('r+b') as stream:
            stream.seek(eboot + 336)
            stream.write(saved)
    assert sha(fixture) == before_hash
    try:
        module.apply_patch(fixture, fixture, payload=payload)
        raise AssertionError('Original overwrite accepted')
    except ValueError as exc:
        overwrite_rejection = str(exc)
    report = {'fixture': str(fixture), 'fixture_is_artificial_not_an_observed_external_dump': True, 'canonical_source_size': source.stat().st_size, 'fixture_size': fixture.stat().st_size, 'different_whole_iso_size_and_hash_accepted': True, 'different_member_lba_and_iso_dates_accepted': True, 'tail_padding_and_system_area_differences_preserved': True, 'default_output_name': Path(result['output']).name, 'application': result, 'independent_fixed_layout': independent, 'modified_eboot_rejected': rejection, 'overwrite_rejected': overwrite_rejection, 'runtime_tested': False}
    (REPORT / 'dump-compatibility-v1.0.1.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print({k: v for k, v in report.items() if k not in ('application', 'independent_fixed_layout')})
if __name__ == '__main__':
    main()
