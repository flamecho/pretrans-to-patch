from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
WORK = Path(_ptp_config.value('input_8d480bcbc4'))
SCRATCH = WORK / 'scratch_writer_scenario_roundtrip_20261203'
PACK = SCRATCH / 'pack'
READBACK = SCRATCH / 'readback'
PSBUILD = Path(_ptp_config.value('input_4a78cb183b'))
PSBDECOMPILE = Path(_ptp_config.value('input_0b5a5e3bd2'))

def run(args: list[str], cwd: Path) -> str:
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    output = result.stdout + result.stderr
    if result.returncode:
        raise RuntimeError(f'Command failed ({result.returncode}): {args}\n{output[-5000:]}')
    return output

def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def load_json(path: Path) -> object:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def main() -> None:
    if PACK.exists() or READBACK.exists():
        raise FileExistsError(f'Probe output already exists under {SCRATCH}')
    PACK.mkdir(parents=True)
    eboot = (WORK / 'source' / 'PSP_GAME' / 'SYSDIR' / 'EBOOT.BIN.dec').read_bytes()
    keys = {match.group(1).decode('ascii') for match in re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', eboot)}
    if len(keys) != 1:
        raise ValueError(f'Expected one PSB key marker, found {len(keys)}')
    key = keys.pop()
    original_info = WORK / 'plain' / 'scenario_info.psb.m'
    original_body = WORK / 'plain' / 'scenario_body.bin'
    original_json = SCRATCH / 'scenario_info.psb.m.json'
    shutil.copy2(original_info, PACK / original_info.name)
    shutil.copy2(original_body, PACK / original_body.name)
    shutil.copy2(original_json, PACK / original_json.name)
    sidecar = SCRATCH / 'scenario_info.psb.m.resx.json'
    if sidecar.exists():
        shutil.copy2(sidecar, PACK / sidecar.name)
    info = load_json(original_json)
    source_members: dict[str, object] = {}
    member_dir = PACK / 'scenario'
    member_dir.mkdir()
    for entry in sorted((SCRATCH / 'scenario').glob('*.scn.m.json')):
        name = entry.name.removesuffix('.json')
        document = load_json(entry)
        source_members[name] = document
        (member_dir / name).write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        shutil.copy2(entry, member_dir / entry.name)
        source_sidecar = entry.with_name(entry.name + '.resx.json')
        if source_sidecar.exists():
            shutil.copy2(source_sidecar, member_dir / source_sidecar.name)
    indexed = set(info['file_info'])
    if indexed != {name.removesuffix('.scn.m') for name in source_members}:
        raise ValueError(f'Scenario member mismatch: index={len(indexed)}, sources={len(source_members)}')
    pack_log = run([str(PSBUILD), 'info-psb', '-i', '-1by1', '-k', key, '-l', '131', 'scenario_info.psb.m.json'], PACK)
    built_info = PACK / 'scenario_info.psb.m'
    built_body = PACK / 'scenario_body.bin'
    if not built_info.is_file() or not built_body.is_file():
        raise FileNotFoundError('Scenario writer did not emit both archive outputs')
    READBACK.mkdir()
    shutil.copy2(built_info, READBACK / built_info.name)
    shutil.copy2(built_body, READBACK / built_body.name)
    read_log = run([str(PSBDECOMPILE), 'info-psb', '-k', key, '-l', '131', '-a', '-o', str(READBACK), built_info.name], READBACK)
    output_info_path = READBACK / 'scenario_info.psb.m.json'
    output_info = load_json(output_info_path)
    if set(output_info['file_info']) != indexed:
        raise ValueError('Rebuilt scenario index changed the member-name set')
    output_members: dict[str, object] = {}
    for entry in sorted((READBACK / 'scenario').glob('*.scn.m.json')):
        output_members[entry.name.removesuffix('.json')] = load_json(entry)
    if set(output_members) != set(source_members):
        raise ValueError(f'Readback member set changed: {len(source_members)} -> {len(output_members)}')
    changed = [name for name, before in source_members.items() if output_members[name] != before]
    if changed:
        raise ValueError(f'Scenario semantic differences after roundtrip: {changed[:10]}')
    report = {'status': 'PASS', 'test_only': True, 'source_iso_modified': False, 'source_info_sha256': digest(original_info), 'source_body_sha256': digest(original_body), 'rebuilt_info_bytes': built_info.stat().st_size, 'rebuilt_body_bytes': built_body.stat().st_size, 'original_body_bytes': original_body.stat().st_size, 'indexed_members': len(indexed), 'members_read_back': len(output_members), 'semantic_member_differences': changed, 'source_member_set_matches_index': True, 'rebuilt_member_set_matches_index': True, 'runtime_tested': False, 'pack_log': pack_log, 'readback_log': read_log}
    (WORK / 'audit' / 'scenario_writer_roundtrip.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
