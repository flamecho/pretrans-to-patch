from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import hashlib
import json
import sys
from pathlib import Path
SKILL_SCRIPTS = Path(_ptp_config.value('input_8ac733bac1'))
sys.path.insert(0, str(SKILL_SCRIPTS))
import cpk_stream_repack
WORK = Path(_ptp_config.value('input_3306f3c90e'))
SOURCE_CPK = WORK / 'current_payload' / 'SYSTEM.cpk'
OUTPUT_CPK = WORK / 'build' / 'SYSTEM.cpk'
FONT_DIR = WORK / 'build' / 'patched_system' / 'WINDOW' / 'FONT'
PATCHED_DB = WORK / 'unpacked' / 'patched_system' / 'DATABASE'
REPLACEMENTS = {'WINDOW/FONT/advfont.ffu': FONT_DIR / 'advfont.ffu', 'WINDOW/FONT/advfont2.ffu': FONT_DIR / 'advfont2.ffu', 'WINDOW/FONT/sysfont.ffu': FONT_DIR / 'sysfont.ffu', 'DATABASE/strSystem.gstr': PATCHED_DB / 'strSystem.gstr', 'DATABASE/strOption.gstr': PATCHED_DB / 'strOption.gstr'}

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def main() -> None:
    if not SOURCE_CPK.is_file():
        raise FileNotFoundError(SOURCE_CPK)
    if OUTPUT_CPK.exists():
        raise FileExistsError(OUTPUT_CPK)
    for member, path in REPLACEMENTS.items():
        if not path.is_file():
            raise FileNotFoundError(f'{member}: {path}')
    report = cpk_stream_repack.repack(SOURCE_CPK, OUTPUT_CPK, REPLACEMENTS)
    report['source_path'] = str(SOURCE_CPK)
    report['source_sha256'] = sha256_file(SOURCE_CPK)
    report['updated_members'] = {member: {'path': str(path), 'sha256': sha256_file(path), 'bytes': path.stat().st_size} for member, path in REPLACEMENTS.items()}
    report_path = WORK / 'system_cpk_repack_audit.json'
    report_path.write_text(json.dumps(report, ensure_ascii=True, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
