"""Apply only reviewed, wording-preserving replay synopsis line breaks."""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import re
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
SOURCE_PROPOSAL = AUDIT / 'replay_translation_proposals.json'
INVENTORY_PATH = AUDIT / 'visible_surface_inventory.json'
OUTPUT_PROPOSAL = AUDIT / 'replay_translation_proposals_wrapreviewed_20261204.json'
REPORT_PATH = AUDIT / 'replay_wrap_review_application_20261204.json'
WRAP_LINES: dict[int, list[str]] = _ptp_config.value('wrap_lines_60d9caf180')
UNRESOLVED = {'row_count_or_phrase_boundary': [2, 4, 7, 9, 11, 21, 27, 33, 36, 38, 40, 43, 48, 49, 52, 61, 62, 72, 75, 78, 80, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 102, 103, 105, 106, 107, 108, 120, 121], 'wording_issue_out_of_scope_for_wrap_only': [20, 37, 73]}

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def data_index(location: str) -> int:
    match = re.search('data\\[(\\d+)\\]', location)
    if not match:
        raise ValueError(f'Unexpected replay location: {location}')
    return int(match.group(1))

def main() -> int:
    proposal = read_json(SOURCE_PROPOSAL)
    inventory = read_json(INVENTORY_PATH)
    source_by_location = {item['location']: item for item in inventory['items'] if item['surface'] == 'replay_summary'}
    proposal_by_index = {data_index(item['location']): item for item in proposal['items'] if item['surface'] == 'replay_summary_synopsis'}
    before_sha = sha256(SOURCE_PROPOSAL)
    applied = []
    for index, lines in WRAP_LINES.items():
        item = proposal_by_index.get(index)
        if item is None:
            raise ValueError(f'No synopsis proposal for data[{index}]')
        source_item = source_by_location[item['location']]
        source_lines = source_item['source'].splitlines()
        if len(lines) != len(source_lines):
            raise ValueError(f'data[{index}]: proposed {len(lines)} rows, source has {len(source_lines)}')
        if ''.join(lines) != item['target_unwrapped']:
            raise ValueError(f'data[{index}]: proposed wraps alter target body')
        target_lines = []
        for source_line, content in zip(source_lines, lines):
            indent = re.match('^[ \\t]*', source_line).group(0)
            target_lines.append(indent + content)
        item['target'] = '\n'.join(target_lines)
        item['target_line_count'] = len(target_lines)
        applied.append(index)
    for item in proposal['items']:
        target_body = ''.join((line.strip() for line in item['target'].splitlines()))
        plain_body = ''.join((line.strip() for line in item.get('target_unwrapped', '').splitlines()))
        if target_body != plain_body:
            raise ValueError(f"Body changed at {item['location']}")
    OUTPUT_PROPOSAL.write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'title': '雅恋 PSP 回想梗概软换行审校应用报告', 'generated': '2026-12-04', 'source_proposal': SOURCE_PROPOSAL.name, 'source_proposal_sha256': before_sha, 'reviewed_proposal': OUTPUT_PROPOSAL.name, 'reviewed_proposal_sha256': sha256(OUTPUT_PROPOSAL), 'inventory_sha256': sha256(INVENTORY_PATH), 'synopses_total': len(proposal_by_index), 'changed_data_indices': applied, 'changed_record_count': len(applied), 'unresolved': UNRESOLVED, 'validation': {'only_target_soft_breaks_changed': True, 'target_unwrapped_fields_modified': False, 'source_text_modified': False, 'japanese_hard_line_counts_preserved_for_changed_records': True, 'source_indentation_preserved_for_changed_records': True, 'all_proposal_bodies_unchanged_after_removing_soft_breaks': True}, 'limits': ['没有使用固定行宽或旧的8字阈值。', '尚未在PSP运行时测量实际显示宽度；长行和行数约束冲突仍需实测。', '未写入游戏资源、PSP字库或ISO。']}
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'changed': len(applied), 'indices': applied, 'output': str(OUTPUT_PROPOSAL), 'report': str(REPORT_PATH), 'sha256': report['reviewed_proposal_sha256']}, ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
