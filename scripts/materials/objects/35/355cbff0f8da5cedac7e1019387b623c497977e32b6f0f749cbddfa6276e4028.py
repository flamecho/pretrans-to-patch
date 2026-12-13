"""Build all 36 isolated PSP fonts from the accepted font selections.

The preview-only builder remains untouched. This driver locks the accepted
profiles, refreshes the complete required-character superset, and checkpoints
each resource after its independent PSP compilation/readback succeeds.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
import contextlib
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
ROOT = WORK / 'production_fonts_20261204_r2'
CORPUS = AUDIT / 'production_font_corpus_20261204.json'
CHECKPOINT = ROOT / 'build_checkpoint.json'
APPROVED = WORK / 'preview/user_selected_font_preview_20261203_r2/font_similarity_report.json'
PROPOSALS = ('aux_translation_proposals.json', 'scene_title_translation_proposals.json', 'replay_translation_proposals_wrapreviewed_20261204.json', 'system_prompt_translation_proposals.json')
RESOURCES = [f'textfont{slot}_{size}_{variant}' for slot in range(6) for size in (8, 16, 24) for variant in (0, 1)]

def stamp():
    return datetime.now(timezone(timedelta(hours=8))).isoformat()

def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def refresh_corpus():
    previous = AUDIT / 'user_selected_font_full_coverage_20261203_r3.json'
    required = set(read_json(previous)['required_characters'])
    previous_required = set(required)
    origins = defaultdict(set)
    inputs = [{'path': str(previous), 'sha256': sha(previous)}]
    counts = {}
    for filename in PROPOSALS:
        path = AUDIT / filename
        items = read_json(path)['items']
        counts[filename] = len(items)
        for index, item in enumerate(items):
            location = item.get('location') or item.get('key') or (item.get('locations', [{}])[0].get('location') if item.get('locations') else None) or f'{filename}:items[{index}]'
            for ch in item.get('target', ''):
                if ord(ch) >= 32:
                    required.add(ch)
                    origins[ch].add(location)
        inputs.append({'path': str(path), 'sha256': sha(path)})
    story_path = AUDIT / 'story_translation_match_audit_20261204.json'
    story = read_json(story_path)
    for item in story['proposals']:
        for ch in item['target_candidate']:
            if ord(ch) >= 32:
                required.add(ch)
                origins[ch].add(item['location'])
    counts[story_path.name] = len(story['proposals'])
    inputs.append({'path': str(story_path), 'sha256': sha(story_path)})
    import build_user_selected_font_preview as preview
    from fontTools.ttLib import TTFont
    faces = {}
    cmap_errors = []
    for face in ('hei_400', 'wenkai_light', 'wenyuan_round_regular'):
        font_path = preview.matrix.FACES[face]
        with TTFont(font_path, lazy=True) as font:
            cmap = font.getBestCmap() or {}
            available = {chr(c) for c, glyph in cmap.items() if glyph != '.notdef'}
        missing = sorted(required - available, key=ord)
        faces[face] = {'path': str(font_path), 'sha256': sha(font_path), 'missing': missing, 'missing_count': len(missing)}
        if missing:
            cmap_errors.append(face)
    new_chars = sorted(required - previous_required, key=ord)
    report = {'generated': stamp(), 'status': 'PASS' if not cmap_errors else 'MISSING_GLYPHS', 'scope': 'Superset of all database translations plus current visible-text proposals and restored story macros.', 'required_characters': ''.join(sorted(required, key=ord)), 'required_character_count': len(required), 'previous_required_character_count': len(previous_required), 'new_characters': new_chars, 'new_character_locations': {ch: sorted(origins[ch])[:10] for ch in new_chars}, 'input_records': counts, 'inputs': inputs, 'selected_faces': faces, 'native_lookup_extension_still_required': True, 'runtime_tested': False}
    write_json(CORPUS, report)
    if cmap_errors:
        raise RuntimeError(f'Missing required font glyphs: {cmap_errors}')
    print(json.dumps({k: report[k] for k in ('status', 'required_character_count', 'new_characters')}, ensure_ascii=False), flush=True)

def configure_builder(resource):
    import build_user_selected_font_resource as builder
    fast_dependency = AUDIT / 'local_numpy'
    if fast_dependency.is_dir():
        sys.path.insert(0, str(fast_dependency))
        import numpy as np
        from PIL import Image, ImageFilter

        def square_maximum(image, radius):
            array = np.asarray(image)
            h, w = array.shape
            padded_x = np.pad(array, ((0, 0), (radius, radius)), mode='edge')
            horizontal = padded_x[:, :w].copy()
            for offset in range(1, radius * 2 + 1):
                np.maximum(horizontal, padded_x[:, offset:offset + w], out=horizontal)
            padded_y = np.pad(horizontal, ((radius, radius), (0, 0)), mode='edge')
            vertical = padded_y[:h].copy()
            for offset in range(1, radius * 2 + 1):
                np.maximum(vertical, padded_y[offset:offset + h], out=vertical)
            return Image.fromarray(vertical)
        probe_array = np.random.default_rng(20261204).integers(0, 256, (47, 53), dtype=np.uint8)
        probe = Image.fromarray(probe_array)
        for radius in (1, 2, 3, 4, 5, 6, 9, 10, 15):
            reference = probe.filter(ImageFilter.MaxFilter(radius * 2 + 1))
            if square_maximum(probe, radius).tobytes() != reference.tobytes():
                raise ValueError(f'Accelerated raster filter differs at radius {radius}')

        def dilate(image, radius_pixels):
            radius = max(1, round(radius_pixels * builder.selected_preview.matrix.SCALE))
            return square_maximum(image, radius)
        builder.selected_preview.matrix.dilate = dilate
    native_profile = builder.selected_profile
    approved_profiles = {p['source_index']: p for p in read_json(APPROVED)['profiles'] if p['index'] in (1, 3, 9, 13)}

    def production_profile(slot):
        if slot in (2, 5):
            return native_profile(slot)
        approved = approved_profiles[slot]
        profile = {'source': slot, 'label': approved['source_label'], 'face': approved['candidate_face'], 'candidate': approved['candidate'], 'weight': approved['weight'], 'thin': 0.0, 'bold': approved['synthetic_bold_at_16'], 'outline_variant_0': 0.375, 'outline_variant_1': 0.625, 'variant_shift_x_ratio': 0.625, 'variant_shift_y_ratio': 0.625, 'variant_shift_alpha': 0.6}
        size = builder.selected_preview.matrix.SAMPLE_SIZE
        profile['outline_variant_0'] = max(0.25, 0.375 * size / 16) * 16 / size
        profile['outline_variant_1'] = max(0.25, 0.625 * size / 16) * 16 / size
        builder.selected_preview.matrix.PROFILES = [profile]
        builder.selected_preview.matrix.calibrate_profiles()
        if size == 16:
            if profile['em_by_size'] != approved['em_by_size']:
                raise ValueError(f'Accepted 16px calibration drift: slot {slot}')
        if resource.endswith('_0'):
            profile.update({'outline_variant_0': 0.0, 'native_variant_masks': True, 'downsample_filter': 'BOX'})
        return profile
    builder.selected_profile = production_profile
    builder.FULL_COVERAGE = CORPUS
    builder.SCRATCH_ROOT = ROOT
    sys.argv = [str(AUDIT / 'build_user_selected_font_resource.py'), resource]
    return builder

def worker(resource):
    if resource not in RESOURCES:
        raise ValueError(resource)
    source_hash = sha(__file__)
    log_dir = ROOT / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    with (log_dir / f'{resource}.log').open('w', encoding='utf-8') as stream:
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            builder = configure_builder(resource)
            builder.main()
    report_path = ROOT / resource / 'resource_build_report.json'
    report = read_json(report_path)
    report['test_only'] = False
    report['production_staging_only'] = True
    report['required_corpus_sha256'] = sha(CORPUS)
    report['driver_sha256'] = source_hash
    report['accepted_profile_evidence'] = str(APPROVED if report['slot_size_variant']['slot'] not in (2, 5) else WORK / 'preview/wenyuan_no_outline_20261204_r4/preview_manifest.json')
    write_json(report_path, report)

def batch():
    ROOT.mkdir(exist_ok=True)
    existing_reports = list(ROOT.glob('textfont*/resource_build_report.json'))
    if not existing_reports:
        refresh_corpus()
    elif not CORPUS.is_file():
        raise FileNotFoundError(CORPUS)
    required = read_json(CORPUS)['required_character_count']
    completed = []
    for resource in RESOURCES:
        report_path = ROOT / resource / 'resource_build_report.json'
        if report_path.is_file():
            previous = read_json(report_path)
            if previous['status'] != 'PASS' or previous.get('required_corpus_sha256') != sha(CORPUS):
                raise ValueError(f'Existing font checkpoint is incompatible: {resource}')
        else:
            print(f'BUILD {resource}', flush=True)
            result = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--resource', resource])
            if result.returncode:
                raise RuntimeError(f'Font build failed; inspect logs/{resource}.log')
        report = read_json(report_path)
        if report['status'] != 'PASS' or report['required_character_count'] != required:
            raise ValueError(f'Invalid completed font report: {resource}')
        psb = ROOT / resource / 'built' / f'{resource}.psb'
        if sha(psb) != report['compiled_psb_sha256']:
            raise ValueError(f'Compiled font hash drift: {resource}')
        completed.append({'resource': resource, 'psb': str(psb), 'bytes': psb.stat().st_size, 'sha256': sha(psb), 'required_glyphs': report['required_character_count'], 'mappings': report['readback_mapping_count'], 'added_pages': report['added_texture_page_count']})
        write_json(CHECKPOINT, {'updated': stamp(), 'status': 'PASS' if len(completed) == len(RESOURCES) else 'BUILDING', 'completed_count': len(completed), 'total_resources': len(RESOURCES), 'required_corpus_sha256': sha(CORPUS), 'resources': completed, 'runtime_tested': False, 'game_resources_written': False})
        print(f'PASS {len(completed)}/{len(RESOURCES)} {resource}', flush=True)

def main():
    sys.path.insert(0, _ptp_config.value('input_b77f5a2181'))
    parser = argparse.ArgumentParser()
    parser.add_argument('--resource')
    parser.add_argument('--corpus-only', action='store_true')
    args = parser.parse_args()
    if args.corpus_only:
        refresh_corpus()
    elif args.resource:
        worker(args.resource)
    else:
        batch()
if __name__ == '__main__':
    main()
