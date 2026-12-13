"""Validate the replay title/synopsis translation proposal against its inventory."""
from __future__ import annotations
import collections
import hashlib
import json
import re
from pathlib import Path
HERE = Path(__file__).resolve().parent
INVENTORY_PATH = HERE / 'visible_surface_inventory.json'
PROPOSAL_PATH = HERE / 'replay_translation_proposals.json'
REPORT_PATH = HERE / 'replay_translation_validation.json'
SURFACE = 'replay_summary'
PROPOSAL_SURFACES = {'replay_summary_title', 'replay_summary_synopsis'}
CONTROL_PATTERN = re.compile('\\$[A-Za-z]|%[A-Za-z0-9]+|\\{[^{}]+\\}|\\\\[nrt]')
DANGLING_END = set('的地得和与在把将从向对为被让给跟及而又还仍才却就便')
DANGLING_START = set('的地得了着上下来去和与被把将从向给及而且呢吗')

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def main() -> int:
    inventory = read_json(INVENTORY_PATH)
    proposal = read_json(PROPOSAL_PATH)
    source_items = [item for item in inventory['items'] if item['surface'] == SURFACE]
    proposal_items = proposal['items']
    source_by_location = {item['location']: item for item in source_items}
    proposal_by_location = {item['location']: item for item in proposal_items}
    missing_locations = sorted(source_by_location.keys() - proposal_by_location.keys())
    extra_locations = sorted(proposal_by_location.keys() - source_by_location.keys())
    location_source_mismatches = []
    line_count_mismatches = []
    indentation_mismatches = []
    unwrapped_mismatches = []
    control_mismatches = []
    empty_targets = []
    provenance_mismatches = []
    wrap_review = []
    source_targets: dict[tuple[str, str], set[str]] = collections.defaultdict(set)
    synopsis_line_widths = []
    punctuation_cuts = 0
    all_synopsis_cuts = 0
    for item in proposal_items:
        location = item['location']
        source_item = source_by_location.get(location)
        if source_item and item['source'] != source_item['source']:
            location_source_mismatches.append(location)
        source_lines = item['source'].splitlines()
        target_lines = item['target'].splitlines()
        actual_source_count = len(source_lines)
        actual_target_count = len(target_lines)
        if actual_source_count != actual_target_count or item.get('source_line_count') != actual_source_count or item.get('target_line_count') != actual_target_count:
            line_count_mismatches.append({'location': location, 'actual_source': actual_source_count, 'actual_target': actual_target_count, 'recorded_source': item.get('source_line_count'), 'recorded_target': item.get('target_line_count')})
        for line_number, (source_line, target_line) in enumerate(zip(source_lines, target_lines)):
            source_indent = source_line[:len(source_line) - len(source_line.lstrip())]
            target_indent = target_line[:len(target_line) - len(target_line.lstrip())]
            if source_indent != target_indent:
                indentation_mismatches.append({'location': location, 'line': line_number})
        unwrapped = ''.join((line.strip() for line in target_lines))
        recorded_unwrapped = ''.join((line.strip() for line in item.get('target_unwrapped', '').splitlines()))
        if unwrapped != recorded_unwrapped:
            unwrapped_mismatches.append(location)
        if collections.Counter(CONTROL_PATTERN.findall(item['source'])) != collections.Counter(CONTROL_PATTERN.findall(item['target'])):
            control_mismatches.append(location)
        if not item['target'].strip():
            empty_targets.append(location)
        if item.get('provenance') != '当前模型补译；译库中无此字段译文。':
            provenance_mismatches.append(location)
        source_targets[item['surface'], item['source']].add(item.get('target_unwrapped', ''))
        if item['surface'] == 'replay_summary_synopsis':
            source_widths = [len(line.strip()) for line in source_lines]
            target_widths = [len(line.strip()) for line in target_lines]
            synopsis_line_widths.extend(target_widths)
            for index, (left, right) in enumerate(zip(target_lines, target_lines[1:])):
                left = left.strip()
                right = right.strip()
                if not left or not right:
                    continue
                all_synopsis_cuts += 1
                if left[-1] in '，。！？；：、…—～,.;:!?':
                    punctuation_cuts += 1
                reasons = []
                if left[-1] in DANGLING_END:
                    reasons.append('line ends in a likely dangling function word')
                if right[0] in DANGLING_START:
                    reasons.append('next line starts in a likely continuation word')
                if reasons:
                    wrap_review.append({'location': location, 'line_break_after_line': index, 'left_tail': left[-12:], 'right_head': right[:12], 'reasons': reasons})
    duplicate_source_divergence = [{'surface': surface, 'source': source} for (surface, source), targets in source_targets.items() if len(targets) > 1]
    summary_titles = sum((item['surface'] == 'replay_summary_title' for item in proposal_items))
    synopsis_count = sum((item['surface'] == 'replay_summary_synopsis' for item in proposal_items))
    report = {'title': 'Replay translation proposal validation', 'generated': '2026-12-02', 'inventory_path': INVENTORY_PATH.name, 'inventory_sha256': sha256(INVENTORY_PATH), 'proposal_path': PROPOSAL_PATH.name, 'proposal_sha256': sha256(PROPOSAL_PATH), 'coverage': {'inventory_records': len(source_items), 'proposal_records': len(proposal_items), 'titles': summary_titles, 'synopses': synopsis_count, 'missing_locations': len(missing_locations), 'extra_locations': len(extra_locations), 'location_source_mismatches': len(location_source_mismatches)}, 'structural_checks': {'hard_line_count_mismatches': len(line_count_mismatches), 'indentation_mismatches': len(indentation_mismatches), 'target_unwrapped_mismatches': len(unwrapped_mismatches), 'control_token_mismatches': len(control_mismatches), 'empty_targets': len(empty_targets), 'provenance_mismatches': len(provenance_mismatches), 'duplicate_source_translation_divergence': len(duplicate_source_divergence)}, 'synopsis_layout_metrics': {'line_breaks': all_synopsis_cuts, 'breaks_after_punctuation': punctuation_cuts, 'punctuation_break_ratio': round(punctuation_cuts / all_synopsis_cuts, 4) if all_synopsis_cuts else 0, 'target_line_width_min': min(synopsis_line_widths, default=0), 'target_line_width_max': max(synopsis_line_widths, default=0), 'dangling_word_break_review_candidates': len(wrap_review), 'review_note': 'Heuristic only: candidates need contextual review; this is not a translation error count.'}, 'details': {'missing_locations': missing_locations, 'extra_locations': extra_locations, 'location_source_mismatches': location_source_mismatches, 'line_count_mismatches': line_count_mismatches, 'indentation_mismatches': indentation_mismatches, 'target_unwrapped_mismatches': unwrapped_mismatches, 'control_token_mismatches': control_mismatches, 'empty_targets': empty_targets, 'provenance_mismatches': provenance_mismatches, 'duplicate_source_translation_divergence': duplicate_source_divergence, 'dangling_word_break_review_candidates': wrap_review}}
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report['coverage'], ensure_ascii=False, indent=2))
    print(json.dumps(report['structural_checks'], ensure_ascii=False, indent=2))
    print(json.dumps(report['synopsis_layout_metrics'], ensure_ascii=False, indent=2))
    structural_errors = missing_locations or extra_locations or location_source_mismatches or line_count_mismatches or indentation_mismatches or unwrapped_mismatches or control_mismatches or empty_targets or provenance_mismatches or duplicate_source_divergence
    return 1 if structural_errors else 0
if __name__ == '__main__':
    raise SystemExit(main())
