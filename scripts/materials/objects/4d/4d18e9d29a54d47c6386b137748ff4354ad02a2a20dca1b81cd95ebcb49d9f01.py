from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
WORK = Path(_ptp_config.value('input_c2fa0bbc11'))
SCRATCH = WORK / 'scratch_writer_script_roundtrip_20261203'
PACK = SCRATCH / 'pack_v4'
READBACK = SCRATCH / 'readback_v4'
PSBUILD = Path(_ptp_config.value('input_d29ab11d78'))
PSBDECOMPILE = Path(_ptp_config.value('input_515b4d253f'))

def run(args: list[str], cwd: Path) -> str:
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    output = result.stdout + result.stderr
    if result.returncode:
        raise RuntimeError(f'Command failed ({result.returncode}): {args}\n{output[-5000:]}')
    return output

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def main() -> None:
    if PACK.exists() or READBACK.exists():
        raise FileExistsError(f'Probe output already exists under {SCRATCH}')
    PACK.mkdir(parents=True)
    eboot = (WORK / 'source' / 'PSP_GAME' / 'SYSDIR' / 'EBOOT.BIN.dec').read_bytes()
    keys = {match.group(1).decode('ascii') for match in re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', eboot)}
    if len(keys) != 1:
        raise ValueError(f'Expected one PSB key marker, found {len(keys)}')
    key = keys.pop()
    info_name = 'script_info.psb.m'
    for name in (info_name, 'script_info.psb.m.json', 'script_info.psb.m.resx.json', 'script_body.bin'):
        source = SCRATCH / name if (SCRATCH / name).exists() else WORK / 'plain' / name
        shutil.copy2(source, PACK / name)
    source_members = {}
    member_dir = PACK / 'script'
    member_dir.mkdir()
    for path in sorted((SCRATCH / 'script').glob('*.nut.m')):
        data = path.read_bytes()
        source_members[path.name] = {'bytes': len(data), 'sha256': digest(data)}
        shutil.copy2(path, member_dir / path.name)
    info = json.loads((PACK / 'script_info.psb.m.json').read_text(encoding='utf-8'))
    indexed = set(info['file_info'])
    if indexed != {name.removesuffix('.nut.m') for name in source_members}:
        raise ValueError(f'Script member mismatch: index={len(indexed)}, raw={len(source_members)}')
    pack_log = run([str(PSBUILD), 'info-psb', '-i', '-1by1', '-k', key, '-l', '131', 'script_info.psb.m.json'], PACK)
    built_info = PACK / 'script_info.psb.m'
    built_body = PACK / 'script_body.bin'
    if not built_info.is_file() or not built_body.is_file():
        raise FileNotFoundError('Raw script writer did not emit both archive outputs')
    READBACK.mkdir()
    shutil.copy2(built_info, READBACK / built_info.name)
    shutil.copy2(built_body, READBACK / built_body.name)
    read_log = run([str(PSBDECOMPILE), 'info-psb', '-k', key, '-l', '131', '-a', '-o', str(READBACK), built_info.name], READBACK)
    output_info = json.loads((READBACK / 'script_info.psb.m.json').read_text(encoding='utf-8'))
    if set(output_info['file_info']) != indexed:
        raise ValueError('Rebuilt script index changed member names')
    output_members = {}
    for path in sorted((READBACK / 'script').iterdir()):
        if not path.is_file():
            continue
        data = path.read_bytes()
        output_members[path.name] = {'bytes': len(data), 'sha256': digest(data)}
    if output_members != source_members:
        mismatches = sorted((name for name in set(output_members) | set(source_members) if output_members.get(name) != source_members.get(name)))
        raise ValueError(f'Raw script member bytes changed: {mismatches[:10]}')
    report = {'status': 'PASS', 'test_only': True, 'source_iso_modified': False, 'indexed_members': len(indexed), 'raw_members_read_back': len(output_members), 'raw_members_byte_identical': True, 'original_body_bytes': (WORK / 'plain' / 'script_body.bin').stat().st_size, 'rebuilt_body_bytes': built_body.stat().st_size, 'original_info_bytes': (WORK / 'plain' / 'script_info.psb.m').stat().st_size, 'rebuilt_info_bytes': built_info.stat().st_size, 'runtime_tested': False, 'pack_log': pack_log, 'readback_log': read_log}
    (WORK / 'audit' / 'script_writer_raw_roundtrip.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
