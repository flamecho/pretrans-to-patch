"""Rebuild and independently read the native 36-member font archive."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
import build_production_fonts_20261204 as production
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
ROOT = WORK / 'production_font_archive_20261205_r2'
PACK = ROOT / 'pack'
READBACK = ROOT / 'readback'
BASELINE = WORK / 'scratch_writer_font_roundtrip_20261203'
PSBUILD = Path(_ptp_config.value('input_6f39c3f50f'))
PSBDECOMPILE = Path(_ptp_config.value('input_c924a249fb'))

def run(args, cwd, log_name):
    result = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    (ROOT / log_name).write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        raise RuntimeError(f'Native font archive operation failed; see {ROOT / log_name}')

def main():
    global ROOT, PACK, READBACK
    parser = argparse.ArgumentParser()
    parser.add_argument('--font-root', type=Path)
    parser.add_argument('--corpus', type=Path)
    parser.add_argument('--output-root', type=Path)
    parser.add_argument('--report', type=Path, default=AUDIT / 'production_font_archive_validation_20261205_r2.json')
    args = parser.parse_args()
    if args.corpus:
        production.CORPUS = args.corpus.resolve()
    if args.font_root:
        production.ROOT = args.font_root.resolve()
        production.CHECKPOINT = production.ROOT / 'build_checkpoint.json'
    if args.output_root:
        ROOT = args.output_root.resolve()
        PACK, READBACK = (ROOT / 'pack', ROOT / 'readback')
    sys.path.insert(0, _ptp_config.value('input_705f7748f5'))
    from PIL import Image
    checkpoint = production.read_json(production.CHECKPOINT)
    if checkpoint['status'] != 'PASS' or checkpoint['completed_count'] != 36:
        raise ValueError('All 36 font resources must pass before archive construction')
    if ROOT.exists():
        raise FileExistsError(f'Preserve previous output and choose a new version: {ROOT}')
    PACK.mkdir(parents=True)
    READBACK.mkdir()
    eboot = (WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN.dec').read_bytes()
    keys = {match.group(1).decode('ascii') for match in re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', eboot)}
    if len(keys) != 1:
        raise ValueError('Could not uniquely identify the source archive key')
    key = keys.pop()
    for name in ('font_info.psb.m', 'font_info.psb.m.json', 'font_info.psb.m.resx.json'):
        shutil.copy2(BASELINE / name, PACK / name)
    member_dir = PACK / 'font'
    member_dir.mkdir()
    expected = {}
    for entry in checkpoint['resources']:
        name = entry['resource']
        built = Path(entry.get('psb') or entry.get('path'))
        if production.sha(built) != entry['sha256']:
            raise ValueError(f'Production font hash drift: {name}')
        member = f'{name}.psb.m'
        shutil.copy2(built, member_dir / member)
        expected[name] = production.read_json(production.ROOT / name / 'readback' / f'{name}.json')
    index = production.read_json(PACK / 'font_info.psb.m.json')
    if set(index['file_info']) != set(expected):
        raise ValueError('Native font archive member set changed')
    print('Compiling native 36-member font archive', flush=True)
    run([PSBUILD, 'info-psb', '-i', '-p', '-1by1', '-k', key, '-l', '131', 'font_info.psb.m.json'], PACK, 'pack.log')
    for name in ('font_info.psb.m', 'font_body.bin'):
        shutil.copy2(PACK / name, READBACK / name)
    print('Independently reopening native font archive', flush=True)
    run([PSBDECOMPILE, 'info-psb', '-k', key, '-l', '131', '-a', '-o', READBACK, 'font_info.psb.m'], READBACK, 'readback.log')
    output_index = production.read_json(READBACK / 'font_info.psb.m.json')
    if set(output_index['file_info']) != set(expected):
        raise ValueError('Readback native font member set changed')
    corpus = production.read_json(production.CORPUS)
    required = set(corpus['required_characters'])
    results = []
    for name, tree in expected.items():
        folder = READBACK / 'font'
        archived = production.read_json(folder / f'{name}.psb.m.json')
        if archived != tree:
            raise ValueError(f'Archived PSB tree changed: {name}')
        if not required.issubset(archived['code']):
            raise ValueError(f'Archived font lost a required mapping: {name}')
        sidecar = production.read_json(folder / f'{name}.psb.m.resx.json')['Resources']
        independent = production.ROOT / name / 'readback'
        independent_resx = production.read_json(independent / f'{name}.resx.json')['Resources']
        page_count = 0
        for page in archived['source']:
            rid = page['pixel'].rsplit('#', 1)[1]
            a = Image.open(folder / sidecar[rid]).convert('RGBA')
            b = Image.open(independent / independent_resx[rid]).convert('RGBA')
            if a.size != b.size or a.tobytes() != b.tobytes():
                raise ValueError(f'Archived font atlas pixels changed: {name}/{rid}')
            page_count += 1
        results.append({'resource': name, 'required_mappings': len(required), 'mapping_count': len(archived['code']), 'atlas_pages_pixel_identical': page_count})
        print(f'VERIFIED {len(results)}/36 {name}', flush=True)
    output = {'status': 'PASS', 'font_root': str(production.ROOT), 'archive_root': str(ROOT), 'date': '2026-12-05', 'archive_members': len(results), 'required_characters_per_resource': len(required), 'source_font_body_bytes': (WORK / 'plain/font_body.bin').stat().st_size, 'rebuilt_font_body_bytes': (PACK / 'font_body.bin').stat().st_size, 'rebuilt_font_body_sha256': production.sha(PACK / 'font_body.bin'), 'rebuilt_font_info_bytes': (PACK / 'font_info.psb.m').stat().st_size, 'rebuilt_font_info_sha256': production.sha(PACK / 'font_info.psb.m'), 'member_semantic_changes_after_archive_pack': 0, 'atlas_pixel_changes_after_archive_pack': 0, 'required_mapping_losses': 0, 'packing_mode': 'verified compiled PSB members, --packed; native MDF shell applied by info-psb', 'results': results, 'source_iso_modified': False, 'runtime_tested': False}
    production.write_json(args.report, output)
    production.write_json(ROOT / 'archive_validation.json', output)
    print(json.dumps({k: v for k, v in output.items() if k != 'results'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
