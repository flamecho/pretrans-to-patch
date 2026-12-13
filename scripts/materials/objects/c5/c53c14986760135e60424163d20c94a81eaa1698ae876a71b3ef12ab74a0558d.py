"""Pack and independently reopen all 43 native Squirrel script members."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
import build_production_fonts_20261204 as production
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
ROOT = WORK / 'production_script_archive_20261204_r1'
PACK, READBACK = (ROOT / 'pack', ROOT / 'readback')
BASE = WORK / 'scratch_writer_script_roundtrip_20261203'
PSBUILD = Path(_ptp_config.value('input_a7d39274bb'))
PSBDECOMPILE = Path(_ptp_config.value('input_e1a9596964'))

def main():
    global ROOT, PACK, READBACK
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-root', type=Path, default=ROOT)
    parser.add_argument('--literal-root', type=Path, default=WORK / 'production_script_literals_20261204_r2')
    parser.add_argument('--proposals', type=Path, default=AUDIT / 'script_visible_translation_proposals_20261204.json')
    parser.add_argument('--report', type=Path, default=AUDIT / 'translated_script_archive_validation_20261204.json')
    args = parser.parse_args()
    ROOT = args.output_root.resolve()
    PACK, READBACK = (ROOT / 'pack', ROOT / 'readback')
    if WORK.resolve() not in ROOT.parents:
        raise ValueError("Script archive output must stay in this title's workspace")
    if args.report.exists():
        raise FileExistsError(args.report)
    if ROOT.exists():
        raise FileExistsError(ROOT)
    PACK.mkdir(parents=True)
    READBACK.mkdir()
    eboot = (WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN.dec').read_bytes()
    keys = {m[1].decode('ascii') for m in re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', eboot)}
    if len(keys) != 1:
        raise ValueError('Source archive key is not unique')
    key = keys.pop()
    for filename in ('script_info.psb.m', 'script_info.psb.m.json', 'script_info.psb.m.resx.json'):
        shutil.copy2(BASE / filename, PACK / filename)
    index = production.read_json(PACK / 'script_info.psb.m.json')
    member_dir = PACK / 'script'
    member_dir.mkdir()
    proposals = production.read_json(args.proposals)
    translated = {x['file']: x for x in proposals['files']}
    expected = {}
    for member in index['file_info']:
        name = f'{member}.psb'
        original = WORK / 'plain/script_psb' / name
        if not original.is_file():
            raise FileNotFoundError(original)
        chosen = args.literal_root / name if name in translated else original
        if name in translated and production.sha(chosen) != translated[name]['target_sha256']:
            raise ValueError(f'Translated bytecode hash drift: {name}')
        output_name = f'{member}.nut.m'
        shutil.copy2(chosen, member_dir / output_name)
        expected[output_name] = {'sha256': production.sha(chosen), 'bytes': chosen.stat().st_size, 'translated': name in translated}

    def run(args, cwd, log):
        result = subprocess.run([str(x) for x in args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
        (ROOT / log).write_text(result.stdout + result.stderr, encoding='utf-8')
        if result.returncode:
            raise RuntimeError(f'Script archive operation failed; see {log}')
    run([PSBUILD, 'info-psb', '-i', '-1by1', '-k', key, '-l', '131', 'script_info.psb.m.json'], PACK, 'pack.log')
    for filename in ('script_info.psb.m', 'script_body.bin'):
        shutil.copy2(PACK / filename, READBACK / filename)
    run([PSBDECOMPILE, 'info-psb', '-k', key, '-l', '131', '-a', '-o', READBACK, 'script_info.psb.m'], READBACK, 'readback.log')
    actual = {p.name: {'sha256': production.sha(p), 'bytes': p.stat().st_size} for p in (READBACK / 'script').iterdir() if p.is_file()}
    if set(actual) != set(expected):
        raise ValueError('Native script member set changed')
    for name, item in expected.items():
        if actual[name] != {k: item[k] for k in ('sha256', 'bytes')}:
            raise ValueError(f'Raw Squirrel bytes changed during archive pack: {name}')
    report = {'status': 'PASS', 'archive_members': len(expected), 'translated_script_members': sum((x['translated'] for x in expected.values())), 'unchanged_script_members': sum((not x['translated'] for x in expected.values())), 'translated_literals': sum((item['source'] != item['target'] for item in proposals['items'])), 'audited_literal_records': proposals['records'], 'readback_raw_member_differences': 0, 'script_body_bytes': (PACK / 'script_body.bin').stat().st_size, 'script_body_sha256': production.sha(PACK / 'script_body.bin'), 'script_info_bytes': (PACK / 'script_info.psb.m').stat().st_size, 'script_info_sha256': production.sha(PACK / 'script_info.psb.m'), 'members': expected, 'runtime_tested': False, 'source_iso_modified': False}
    report.update(proposals_path=str(args.proposals.resolve()), proposals_sha256=production.sha(args.proposals), literal_root=str(args.literal_root.resolve()))
    production.write_json(args.report, report)
    production.write_json(ROOT / 'archive_validation.json', report)
    print(json.dumps({k: v for k, v in report.items() if k != 'members'}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
