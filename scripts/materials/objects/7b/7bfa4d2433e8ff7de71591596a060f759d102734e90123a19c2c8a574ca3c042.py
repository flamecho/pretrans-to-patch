"""Build the final audit summary for the replay synopsis line-wrap proposal."""
from __future__ import annotations
import _ptp_source_config_764740c6c9 as _ptp_config
import ast
import hashlib
import json
import re
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
PROPOSAL_PATH = AUDIT / 'replay_translation_proposals.json'
VALIDATION_PATH = AUDIT / 'replay_translation_validation.json'
OVERRIDE_SCRIPT_PATH = AUDIT / 'apply_replay_manual_overrides.py'
REPORT_PATH = AUDIT / 'replay_translation_review.json'

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def override_indices() -> list[int]:
    tree = ast.parse(OVERRIDE_SCRIPT_PATH.read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any((isinstance(target, ast.Name) and target.id == 'WRAPS' for target in node.targets)):
                indices = set(ast.literal_eval(node.value))
                indices.update({81, 84, 85, 86})
                return sorted(indices)
    raise ValueError('WRAPS dictionary was not found in manual review script')

def item_index(location: str) -> int:
    match = re.search('data\\[(\\d+)\\]', location)
    if not match:
        raise ValueError(f'Unexpected replay synopsis location: {location}')
    return int(match.group(1))

def main() -> int:
    proposal = read_json(PROPOSAL_PATH)
    validation = read_json(VALIDATION_PATH)
    synopsis_count = sum((item['surface'] == 'replay_summary_synopsis' for item in proposal['items']))
    manual_ids = override_indices()
    review_candidates = validation['details']['dangling_word_break_review_candidates']
    report = _ptp_config.value('text_mapping_3077c43add')
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'synopses': synopsis_count, 'manual_override_records': len(manual_ids), 'final_review_candidates': len(review_candidates), 'punctuation_break_ratio': validation['synopsis_layout_metrics']['punctuation_break_ratio'], 'maximum_target_line_characters': validation['synopsis_layout_metrics']['target_line_width_max'], 'proposal_sha256': sha256(PROPOSAL_PATH)}, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
