from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_50b437fb59 as _ptp_config
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
ROOT = Path(_ptp_config.value('input_9b281d5b9c'))
STAGE = ROOT / 'stage_font_geometry_2026-12-04_v0.3.7_from_v0.3.6_116_retry3'
PAYLOAD = STAGE / 'payload'
DOCUMENTS = STAGE / 'documents'
RELEASE_REPORT = ROOT / 'reports' / 'complete_release_2026-12-04_v0.3.7.json'
WRAP_INPUT = DOCUMENTS / 'SOFT-WRAP-AUDIT.json'
SOURCE_ROWS = ROOT / 'reports' / 'extraction_reaudit' / 'extract_input' / 'extraction_rows.json'
OUTPUT = ROOT / 'reports' / 'soft_wrap_candidate_v0.3.8_from_v0.3.7.json'
FONT_SIZE_FOR_AUDIT = 45.0
MAX_ROWS = 3
sys.path.insert(0, str(ROOT / 'scripts'))
import reflow_soft_wrap_v0_3_6 as wrap

def digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def main() -> None:
    release = json.loads(RELEASE_REPORT.read_text(encoding='utf-8'))
    if release.get('status') != 'PASS' or release.get('runtime_tested') is not False:
        raise ValueError('v0.3.7 is not the expected statically verified baseline')
    package = Path(release['package'])
    if digest_file(package) != release['sha256']:
        raise ValueError('v0.3.7 package hash differs from the release report')
    if not WRAP_INPUT.is_file() or not PAYLOAD.is_dir():
        raise FileNotFoundError('v0.3.7 payload or included wrap audit is missing')
    wrap.BASE_PAYLOAD = PAYLOAD
    metrics, face = wrap.read_font_metrics(PAYLOAD / 'romfs/Data/StreamingAssets/aa/Switch' / wrap.FONT_BUNDLE_NAME)
    profiles, _ = wrap.inspect_profiles(PAYLOAD, face)
    normal = profiles['NORMAL']
    size_ratio = FONT_SIZE_FOR_AUDIT / float(normal['font_size'])
    normal['font_size'] = FONT_SIZE_FOR_AUDIT
    normal['line_pitch'] = (normal['line_pitch'] - normal['line_spacing']) * size_ratio + normal['line_spacing']
    automode = profiles['AUTOMODE']
    automode['font_size'] *= size_ratio
    automode['line_pitch'] = (automode['line_pitch'] - automode['line_spacing']) * size_ratio + automode['line_spacing']
    normal['max_rows'] = MAX_ROWS
    automode['max_rows'] = MAX_ROWS
    fitting_profiles = [normal, automode]
    unpack = wrap.read_json(wrap.UNPACK_SUMMARY)
    wrap.PROTECTED_HAN_BIGRAMS, phrase_mining = wrap.build_protected_han_bigrams(PAYLOAD, unpack['script_bundles'])
    protected_names = wrap.build_protected_names()
    source_rows = {(row['script'], int(row['line'])): row for row in json.loads(SOURCE_ROWS.read_text(encoding='utf-8')) if row.get('kind') == 'CMsg'}
    old_audit = json.loads(WRAP_INPUT.read_text(encoding='utf-8'))
    counts = Counter()
    output_rows = []
    unresolved = []
    final_row_counts = Counter()
    break_tiers = Counter()
    line_length_min = None
    line_length_max = 0
    for old in old_audit['changed_records']:
        if str(old.get('mode', '')).upper() != 'NORMAL':
            continue
        counts['normal_records_reviewed'] += 1
        baseline_break_text = str(old['break_text'])
        flat = baseline_break_text.replace('\n', '')
        old_lines = baseline_break_text.split('\n')
        old_widths = []
        for line in old_lines:
            atoms = wrap.tokenize(line, protected_names)
            old_widths.append({profile['source_prefab']: wrap.profile_width(atoms, 0, len(atoms), profile, metrics, set()) for profile in fitting_profiles})
        overwide = any((width > profile['box_width'] + 1e-05 for line_widths in old_widths for profile in fitting_profiles for width in [line_widths[profile['source_prefab']]]))
        if not overwide:
            continue
        counts['overwide_records'] += 1
        planned, attempts = wrap.width_required_plan(flat, MAX_ROWS, fitting_profiles, normal, metrics, protected_names, set())
        selector = (old['script'], int(old['line']))
        source = source_rows.get(selector, {})
        source_text = str(source.get('text', ''))
        if planned is None:
            unresolved.append({'script': selector[0], 'line': selector[1], 'source_key': old.get('source_key'), 'mode': 'NORMAL', 'source_text': source_text, 'baseline_break_text': baseline_break_text, 'flattened_text_sha256': hashlib.sha256(flat.encode('utf-8')).hexdigest(), 'attempts': attempts})
            counts['unresolved'] += 1
            continue
        lines, cuts, primary_widths = planned
        break_text = '\n'.join(lines)
        if break_text == baseline_break_text:
            raise ValueError(f'Overwide record was not changed: {selector}')
        if break_text.replace('\n', '') != flat:
            raise ValueError(f'Translated text changed while reflowing: {selector}')
        line_widths = []
        visible_lengths = []
        for line in lines:
            atoms = wrap.tokenize(line, protected_names)
            visible_lengths.append(wrap.visible_text_length(line, normal, metrics, protected_names, set()))
            line_widths.append({profile['source_prefab']: round(wrap.profile_width(atoms, 0, len(atoms), profile, metrics, set()), 3) for profile in fitting_profiles})
            if any((line_widths[-1][profile['source_prefab']] > profile['box_width'] + 1e-05 for profile in fitting_profiles)):
                raise ValueError(f'Candidate line still exceeds its box: {selector}')
        for index, line in enumerate(lines):
            if index and wrap.first_visible(wrap.tokenize(line, protected_names), 0, normal, metrics, set()) in wrap.CLOSING_PUNCTUATION | wrap.DASH_PUNCTUATION:
                raise ValueError(f'Candidate begins with punctuation: {selector}')
        final_row_counts[len(lines)] += 1
        counts['planned'] += 1
        line_length_min = min(visible_lengths) if line_length_min is None else min(line_length_min, min(visible_lengths))
        line_length_max = max(line_length_max, max(visible_lengths))
        atoms = wrap.tokenize(flat, protected_names)
        positions = [0]
        for atom in atoms:
            positions.append(positions[-1] + len(atom))
        for cut in cuts:
            atom_cut = positions.index(cut)
            cost = wrap.boundary_cost(atoms, atom_cut, normal, metrics, set())
            break_tiers[str(cost[0] if cost else 'invalid')] += 1
        output_rows.append({'script': selector[0], 'line': selector[1], 'source_key': old.get('source_key'), 'mode': 'NORMAL', 'flattened_text_sha256': hashlib.sha256(flat.encode('utf-8')).hexdigest(), 'baseline_break_text': baseline_break_text, 'break_text': break_text, 'cuts': cuts, 'rows_before': len(old_lines), 'rows_after': len(lines), 'visible_line_lengths': visible_lengths, 'line_widths_ui': line_widths, 'break_tiers': [int(wrap.boundary_cost(atoms, positions.index(cut), normal, metrics, set())[0]) for cut in cuts], 'partition_attempts': attempts})
    result = {'title': 'sins of KALEIDO v0.3.8 NORMAL dialogue wrap candidate', 'date': '2026-12-04', 'baseline_release': 'v0.3.7_20261204', 'baseline_package': str(package), 'baseline_package_sha256': release['sha256'], 'runtime_tested': False, 'scope': {'surface': 'translated NORMAL CMsg dialogue rows that exceed the box at the audited font size', 'font_size_for_horizontal_measurement': FONT_SIZE_FOR_AUDIT, 'normal_box_width': normal['box_width'], 'automode_box_width': automode['box_width'], 'max_rows': MAX_ROWS, 'font_advances_and_spacing': 'Read from v0.3.7 assets; only component font-size scaling is applied for the 45pt width audit.', 'wording_policy': 'Only line-feed soft breaks may change; visible translation, actor/key fields, macros, controls, and page boundaries remain fixed.'}, 'font_face': face, 'font_scale_factor_from_prefab': size_ratio, 'phrase_boundary_training': phrase_mining, 'counts': {**dict(counts), 'final_rows': {str(key): value for key, value in sorted(final_row_counts.items())}, 'break_tiers': dict(break_tiers), 'minimum_visible_line_length': line_length_min, 'maximum_visible_line_length': line_length_max}, 'changed_records': output_rows, 'unresolved_or_skipped': unresolved}
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'audit': str(OUTPUT), 'counts': result['counts'], 'unresolved_count': len(unresolved), 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
