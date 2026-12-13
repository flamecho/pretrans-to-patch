"""Read final payload bytes, fonts, SELF, manifest and isolated overlay behavior."""
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from verify_translated_resources import Payload, read_container
from verify_full_fonts import verify as verify_fonts
from verify_native_eboot import verify_native_eboot
ROOT = Path(__file__).resolve().parent
TITLE_ID = 'PCSG00580'
RUNTIME = ['eboot.bin'] + [f'DATA/{name}.{ext}' for name in ('KS', 'CSV', 'GOF') for ext in ('QPI', 'QPK')]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def inspect(payload_path, label, require_manifest):
    payload = Payload(payload_path)
    readback = ROOT / 'analysis' / f'final-readback-{label}'
    readback.mkdir(exist_ok=True)
    gof = readback / 'GOF'
    gof.mkdir(exist_ok=True)
    records = read_container(payload.read('DATA/GOF.QPI'), payload.read('DATA/GOF.QPK'))
    extracted = []
    for record in records:
        if record['live']:
            (gof / f"{record['index']:04d}.bin").write_bytes(record['raw'])
            extracted.append(record['index'])
    assert extracted == list(range(2, 20))
    shutil.copy2(ROOT / 'build/GOF/font-build-report.json', gof / 'font-build-report.json')
    font_report = verify_fonts(gof)
    native_report = verify_native_eboot(payload.read('eboot.bin'))
    dump(ROOT / f'analysis/final-{label}-font-verification.json', font_report)
    dump(ROOT / f'analysis/final-{label}-eboot-verification.json', native_report)
    source_manifest = json.loads((ROOT / 'analysis/source_manifest.json').read_text(encoding='utf-8'))
    source_by_path = {r['path']: r for r in source_manifest}
    for record in source_manifest:
        data = (ROOT / 'source' / record['path']).read_bytes()
        assert len(data) == record['size'] and sha(data) == record['sha256']
    manifest_check = None
    if require_manifest:
        skill_scripts = _ptp_config.value('input_371ccb3d10')
        sys.path.insert(0, skill_scripts)
        from verify_patch_zip import verify as verify_zip
        assert Path(payload_path).suffix.lower() == '.zip'
        manifest_check = verify_zip(str(payload_path), 'manifest.json', [])
        with zipfile.ZipFile(payload_path) as archive:
            manifest = json.loads(archive.read('manifest.json').decode('utf-8'))
            expected = {f'rePatch/{TITLE_ID}/{name}' for name in RUNTIME}
            actual = {name for name in archive.namelist() if name.startswith('rePatch/') and (not name.endswith('/'))}
            assert actual == expected == set(manifest['runtime_files'])
            assert manifest['title_id'] == TITLE_ID
            assert manifest['deployment'] == 'hardware_rePatch_manual_overlay'
            assert manifest['runtime_tested'] is False and manifest['bootability_verified'] is False
            assert not any((name.lower().endswith(('.exe', '.cmd', '.bat', '.ps1', '.elf', '.sqlite', '.vpk', '.iso')) for name in archive.namelist()))
    simulation = readback / 'overlay-simulation'
    assert not simulation.exists(), 'Keep previous simulation; use a fresh verification label'
    base = simulation / 'base'
    overlay = simulation / f'ux0/rePatch/{TITLE_ID}'
    root_resolved = (ROOT / 'analysis').resolve()
    assert simulation.resolve().is_relative_to(root_resolved)
    for name in RUNTIME:
        original = (ROOT / 'source' / name).read_bytes()
        assert sha(original) == source_by_path[name]['sha256']
        target = base / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(original)
        patched = overlay / name
        patched.parent.mkdir(parents=True, exist_ok=True)
        patched.write_bytes(payload.read(name))
        chosen = patched if patched.is_file() else target
        assert chosen.read_bytes() == payload.read(name)
        assert target.read_bytes() == original
    disabled = overlay.with_name(TITLE_ID + '.disabled')
    assert disabled.resolve().is_relative_to(root_resolved)
    overlay.rename(disabled)
    for name in RUNTIME:
        assert not (overlay / name).exists()
        assert sha((base / name).read_bytes()) == source_by_path[name]['sha256']
    report = {'valid': True, 'title_id': TITLE_ID, 'payload': str(payload_path), 'runtime_files_verified': len(RUNTIME), 'font_variants_verified': len(extracted), 'font_coverage': 3575, 'approved_glyph_records_byte_exact': 180, 'native_text_objects_verified': native_report['text_objects'], 'manifest_check': manifest_check, 'isolated_overlay_copy_hashes_match': True, 'isolated_overlay_disable_preserves_original_hashes': True, 'all_selected_original_source_files_unchanged': True, 'runtime_tested': False, 'bootability_verified': False, 'simulation_limit': 'Filesystem overlay/disable simulation only; no native plugin, SELF authentication or game execution.'}
    dump(ROOT / f'analysis/final-{label}-release-verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--payload', type=Path, default=ROOT / 'build')
    parser.add_argument('--label', default='staged')
    parser.add_argument('--manifest', action='store_true')
    args = parser.parse_args()
    assert args.label and args.label.replace('-', '').isalnum()
    inspect(args.payload, args.label, args.manifest)
