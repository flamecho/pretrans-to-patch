"""Rebuild only the twelve slot 0/1/3/4 shadow-on fonts with halo repair."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import contextlib
import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import build_production_fonts_20261204 as production
import build_shadow_edge_preview_20261204 as edge
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
BASE = WORK / 'production_fonts_20261204_r4'
ROOT = WORK / 'production_fonts_20261204_r5'
CORPUS = AUDIT / 'production_font_corpus_20261204_r2.json'
TARGETS = {f'textfont{slot}_{size}_1' for slot in (0, 1, 3, 4) for size in (8, 16, 24)}

def worker(name):
    log_dir = ROOT / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / f'{name}.log').open('w', encoding='utf-8') as stream, contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
        builder = edge.configure(name, full=True)
        builder.SCRATCH_ROOT = ROOT
        builder.FULL_COVERAGE = CORPUS
        references = production.read_json(BASE / name / 'readback' / f'{name}.json')['code']
        builder.assigned_advance = lambda char, size, native: float(references[char]['width'])
        sys.argv = [str(AUDIT / 'build_user_selected_font_resource.py'), name]
        builder.main()
        report_path = ROOT / name / 'resource_build_report.json'
        report = production.read_json(report_path)
        report.update({'test_only': False, 'production_staging_only': True, 'required_corpus_sha256': production.sha(CORPUS), 'halo_repair': {'preview_manifest': str(edge.PREVIEW / 'preview_manifest.json'), 'preview_manifest_sha256': production.sha(edge.PREVIEW / 'preview_manifest.json'), 'premultiplied_luminance_alpha_palette_mapping': True, 'downsample_filter': 'BOX', 'baseline': str(BASE)}, 'advance_policy': 'Exactly preserve independently validated r4 compiled advances, including proportional Latin and pinyin', 'halo_repair_driver_sha256': production.sha(__file__)})
        production.write_json(report_path, report)

def batch():
    ROOT.mkdir(exist_ok=True)
    checkpoint = production.read_json(BASE / 'build_checkpoint.json')
    if checkpoint['status'] != 'PASS' or checkpoint['completed_count'] != 36:
        raise ValueError('The baseline fonts have not finished')
    if checkpoint['required_corpus_sha256'] != production.sha(CORPUS):
        raise ValueError('Baseline font corpus mismatch')
    for item in checkpoint['resources']:
        if production.sha(item['psb']) != item['sha256']:
            raise ValueError('Baseline font binary drift')
    original = {x['resource']: x for x in checkpoint['resources']}

    def invoke(name):
        output = ROOT / name
        if name not in TARGETS:
            if not output.exists():
                shutil.copytree(BASE / name, output)
        elif not (output / 'resource_build_report.json').exists():
            result = subprocess.run([sys.executable, __file__, '--resource', name])
            if result.returncode:
                raise RuntimeError(f'Font edge repair failed; see logs/{name}.log')
        report = production.read_json(output / 'resource_build_report.json')
        psb = output / 'built' / f'{name}.psb'
        if report['status'] != 'PASS' or production.sha(psb) != report['compiled_psb_sha256']:
            raise ValueError(f'Rebuilt font validation failed: {name}')
        if name not in TARGETS and production.sha(psb) != original[name]['sha256']:
            raise ValueError(f'Untouched font binary changed: {name}')
        return {'resource': name, 'psb': str(psb), 'bytes': psb.stat().st_size, 'sha256': production.sha(psb), 'required_glyphs': report['required_character_count'], 'mappings': report['readback_mapping_count'], 'added_pages': report['added_texture_page_count'], 'halo_rebuilt': name in TARGETS}
    completed = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pool.submit(invoke, name): name for name in production.RESOURCES}
        for job in as_completed(jobs):
            item = job.result()
            completed[item['resource']] = item
            production.write_json(ROOT / 'build_checkpoint.json', {'updated': production.stamp(), 'status': 'PASS' if len(completed) == 36 else 'BUILDING', 'completed_count': len(completed), 'total_resources': 36, 'resources': [completed[x] for x in production.RESOURCES if x in completed], 'required_corpus_sha256': production.sha(CORPUS), 'baseline': str(BASE), 'rebuilt_target_count': 12, 'other_font_binary_changes': 0, 'runtime_tested': False, 'game_resources_written': False})
            print(f"PASS {len(completed)}/36 {item['resource']}", flush=True)
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--resource')
    args = parser.parse_args()
    worker(args.resource) if args.resource else batch()
