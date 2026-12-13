"""Apply manually reviewed, line-count-preserving replay synopsis wraps."""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import json
import re
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
PROPOSAL_PATH = AUDIT / 'replay_translation_proposals.json'
INVENTORY_PATH = AUDIT / 'visible_surface_inventory.json'
WRAPS = _ptp_config.value('wraps_cd9ff815b8')

def main() -> int:
    proposal = json.loads(PROPOSAL_PATH.read_text(encoding='utf-8-sig'))
    inventory = json.loads(INVENTORY_PATH.read_text(encoding='utf-8-sig'))
    source_by_location = {item['location']: item for item in inventory['items'] if item['surface'] == 'replay_summary'}
    applied = 0
    for item in proposal['items']:
        if item['surface'] != 'replay_summary_synopsis':
            continue
        index = int(re.search('data\\[(\\d+)\\]', item['location']).group(1))
        if index in {81, 84, 85, 86}:
            match = re.search('只要(?P<person>.+?)在一起，我一定——', item['target_unwrapped'])
            if match is None:
                raise ValueError(f'Could not identify paired character at data[{index}]')
            person = match.group('person')
            lines = ['约定的时刻', '终于到来。', '大家齐聚一堂，', '两名和泉现身。', f'只要{person}', '在一起，', '我一定——']
        elif index in WRAPS:
            lines = WRAPS[index]
        else:
            continue
        source_lines = source_by_location[item['location']]['source'].splitlines()
        if len(lines) != len(source_lines):
            raise ValueError(f'data[{index}] has {len(lines)} target lines but {len(source_lines)} source hard lines')
        item['target_unwrapped'] = ''.join(lines)
        output_lines = []
        for source_line, target_line in zip(source_lines, lines):
            indent = re.match('^\\s*', source_line).group(0)
            output_lines.append(indent + target_line)
        item['target'] = '\n'.join(output_lines)
        item['target_line_count'] = len(output_lines)
        applied += 1
    PROPOSAL_PATH.write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Applied {applied} manually reviewed synopsis wraps.')
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
