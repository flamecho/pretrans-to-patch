from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
WORK = Path(_ptp_config.value('input_46546b8b77'))
SCRATCH = WORK / 'scratch_writer_config_verified'
FREEMOTE = Path(_ptp_config.value('input_e6739fe863'))
PSBUILD = FREEMOTE / 'PsBuild.exe'
PSBDECOMPILE = FREEMOTE / 'PsbDecompile.exe'

def run(args: list[str], cwd: Path) -> str:
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode:
        raise RuntimeError(f'Command failed ({result.returncode}): {args}\n{result.stdout[-2000:]}\n{result.stderr[-2000:]}')
    return result.stdout

def main() -> None:
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    SCRATCH.mkdir()
    source_info = WORK / 'plain' / 'config_info.psb.m'
    source_body = WORK / 'plain' / 'config_body.bin'
    shutil.copy2(source_info, SCRATCH / source_info.name)
    shutil.copy2(source_body, SCRATCH / source_body.name)
    eboot = (WORK / 'source' / 'PSP_GAME' / 'SYSDIR' / 'EBOOT.BIN.dec').read_bytes()
    keys = {match.group(1).decode('ascii') for match in re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', eboot)}
    if len(keys) != 1:
        raise ValueError(f'Expected one PSB key marker, found {len(keys)}')
    key = keys.pop()
    run([str(PSBDECOMPILE), 'info-psb', '-k', key, '-l', '131', '-a', source_info.name], SCRATCH)
    info_path = SCRATCH / 'config_info.psb.m.json'
    info = json.loads(info_path.read_text(encoding='utf-8'))
    member_dir = SCRATCH / 'config'
    original_json: dict[str, object] = {}
    for member_json in sorted(member_dir.glob('*.psb.m.json')):
        name = member_json.name.removesuffix('.psb.m.json')
        document = json.loads(member_json.read_text(encoding='utf-8'))
        original_json[name] = document
        (member_dir / f'{name}.psb.m').write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    target = '%C$S保存成功。'
    text_path = member_dir / 'text.psb.m'
    text_document = json.loads(text_path.read_text(encoding='utf-8'))
    text_document['DIALOG_SAVE_DONE'] = target
    text_path.write_text(json.dumps(text_document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (member_dir / 'text.psb.m.json').write_text(json.dumps(text_document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    pack_output = run([str(PSBUILD), 'info-psb', '-i', '-1by1', '-k', key, '-l', '131', info_path.name], SCRATCH)
    built_info = SCRATCH / 'config_info.psb.m'
    built_body = SCRATCH / 'config_body.bin'
    if not built_info.is_file() or not built_body.is_file() or (not built_body.stat().st_size):
        raise ValueError('M2 config writer did not produce both index and body')
    readback = SCRATCH / 'readback'
    readback.mkdir()
    run([str(PSBDECOMPILE), 'info-psb', '-k', key, '-l', '131', '-a', '-o', str(readback), str(built_info)], SCRATCH)
    output_json: dict[str, object] = {}
    for path in sorted((readback / 'config').glob('*.psb.m.json')):
        output_json[path.name.removesuffix('.psb.m.json')] = json.loads(path.read_text(encoding='utf-8'))
    if set(output_json) != set(original_json):
        raise ValueError(f'Member set changed: {len(original_json)} -> {len(output_json)}')
    if output_json['text']['DIALOG_SAVE_DONE'] != target:
        raise ValueError('Translated prompt did not survive independent info-PSB readback')
    changed = []
    for name, before in original_json.items():
        after = output_json[name]
        if name == 'text':
            expected = dict(before)
            expected['DIALOG_SAVE_DONE'] = target
            if after != expected:
                raise ValueError('Unexpected text member changes')
            changed.append('text:DIALOG_SAVE_DONE')
        elif after != before:
            raise ValueError(f'Unexpected member changes: {name}')
    report = {'status': 'PASS', 'test_only': True, 'source_iso_modified': False, 'source_config_body_sha256': hashlib.sha256(source_body.read_bytes()).hexdigest(), 'rebuilt_info_bytes': built_info.stat().st_size, 'rebuilt_body_bytes': built_body.stat().st_size, 'original_body_bytes': source_body.stat().st_size, 'members_read_back': len(output_json), 'translated_fields_read_back': 1, 'changed_fields': changed, 'unchanged_members_semantically_equal': len(original_json) - 1, 'runtime_tested': False, 'pack_log': pack_output}
    (WORK / 'audit' / 'config_writer_roundtrip.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
