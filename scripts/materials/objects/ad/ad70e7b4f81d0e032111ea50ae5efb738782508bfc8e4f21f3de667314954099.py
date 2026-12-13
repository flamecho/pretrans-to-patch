from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
WORK = Path(_ptp_config.value('input_5724b4e97b'))
SCRATCH = WORK / 'scratch_writer_font_roundtrip_20261203'
PACK = SCRATCH / 'pack_v3'
READBACK = SCRATCH / 'readback_v3'
PSBUILD = Path(_ptp_config.value('input_831b2a2d18'))
PSBDECOMPILE = Path(_ptp_config.value('input_9ddd84cc4f'))

def run(args: list[str], cwd: Path) -> str:
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    output = result.stdout + result.stderr
    if result.returncode:
        raise RuntimeError(f'Command failed ({result.returncode}): {args}\n{output[-5000:]}')
    return output

def load_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def main() -> None:
    if PACK.exists() or READBACK.exists():
        raise FileExistsError(f'Probe output already exists under {SCRATCH}')
    PACK.mkdir(parents=True)
    eboot = (WORK / 'source' / 'PSP_GAME' / 'SYSDIR' / 'EBOOT.BIN.dec').read_bytes()
    keys = {match.group(1).decode('ascii') for match in re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', eboot)}
    if len(keys) != 1:
        raise ValueError(f'Expected one PSB key marker, found {len(keys)}')
    key = keys.pop()
    for name in ('font_info.psb.m', 'font_info.psb.m.json', 'font_info.psb.m.resx.json', 'font_body.bin'):
        source = SCRATCH / name
        shutil.copy2(source, PACK / name)
    source_dir = SCRATCH / 'font'
    pack_dir = PACK / 'font'
    shutil.copytree(source_dir, pack_dir)
    source_members = {}
    assets_dir = pack_dir / 'assets'
    assets_dir.mkdir()
    for member_json in sorted(pack_dir.glob('*.psb.m.json')):
        member_name = member_json.name.removesuffix('.json')
        document = load_json(member_json)
        source_members[member_name] = document
        old_asset_dir = pack_dir / member_name
        new_asset_dir = assets_dir / member_name
        old_asset_dir.rename(new_asset_dir)
        resx_path = pack_dir / f'{member_name}.resx.json'
        resx = load_json(resx_path)
        old_prefix = f'{member_name}/'
        new_prefix = f'assets/{member_name}/'
        resx['Resources'] = {resource_id: resource_path.replace(old_prefix, new_prefix, 1) if resource_path.startswith(old_prefix) else resource_path for resource_id, resource_path in resx['Resources'].items()}
        resx_path.write_text(json.dumps(resx, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (pack_dir / member_name).write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    index = load_json(PACK / 'font_info.psb.m.json')
    indexed = set(index['file_info'])
    if indexed != {name.removesuffix('.psb.m') for name in source_members}:
        raise ValueError(f'Font member mismatch: index={len(indexed)}, source={len(source_members)}')
    pack_log = run([str(PSBUILD), 'info-psb', '-i', '-1by1', '-k', key, '-l', '131', 'font_info.psb.m.json'], PACK)
    built_info = PACK / 'font_info.psb.m'
    built_body = PACK / 'font_body.bin'
    if not built_info.is_file() or not built_body.is_file():
        raise FileNotFoundError('Font writer did not emit both archive outputs')
    READBACK.mkdir()
    shutil.copy2(built_info, READBACK / built_info.name)
    shutil.copy2(built_body, READBACK / built_body.name)
    read_log = run([str(PSBDECOMPILE), 'info-psb', '-k', key, '-l', '131', '-a', '-o', str(READBACK), built_info.name], READBACK)
    output_index = load_json(READBACK / 'font_info.psb.m.json')
    if set(output_index['file_info']) != indexed:
        raise ValueError('Rebuilt font index changed the member-name set')
    output_members = {}
    for member_json in sorted((READBACK / 'font').glob('*.psb.m.json')):
        name = member_json.name.removesuffix('.json')
        output_members[name] = load_json(member_json)
    if output_members != source_members:
        changed = sorted((name for name in set(output_members) | set(source_members) if output_members.get(name) != source_members.get(name)))
        raise ValueError(f'Font PSB semantic differences after roundtrip: {changed[:10]}')
    resource_source = {}
    for path in sorted(source_dir.glob('*.psb.m')):
        if path.is_dir():
            for resource in sorted(path.glob('*.png')):
                resource_source[f'{path.name}/{resource.name}'] = digest(resource)
    resource_output = {}
    for path in sorted((READBACK / 'font').glob('*.psb.m')):
        if path.is_dir():
            for resource in sorted(path.glob('*.png')):
                resource_output[f'{path.name}/{resource.name}'] = digest(resource)
    if set(resource_output) != set(resource_source):
        raise ValueError(f'Font image-resource set changed: {len(resource_source)} -> {len(resource_output)}')
    image_differences = sorted((name for name in resource_source if resource_source[name] != resource_output[name]))
    if image_differences:
        raise ValueError(f'Font PNG bytes changed after roundtrip: {image_differences[:10]}')
    report = {'status': 'PASS', 'test_only': True, 'source_iso_modified': False, 'indexed_members': len(indexed), 'members_read_back': len(output_members), 'psb_semantic_differences': [], 'image_resources_read_back': len(resource_output), 'image_resource_bytes_changed': image_differences, 'original_body_bytes': (WORK / 'plain' / 'font_body.bin').stat().st_size, 'rebuilt_body_bytes': built_body.stat().st_size, 'original_info_bytes': (WORK / 'plain' / 'font_info.psb.m').stat().st_size, 'rebuilt_info_bytes': built_info.stat().st_size, 'runtime_tested': False, 'pack_log': pack_log, 'readback_log': read_log}
    (WORK / 'audit' / 'font_writer_roundtrip.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
