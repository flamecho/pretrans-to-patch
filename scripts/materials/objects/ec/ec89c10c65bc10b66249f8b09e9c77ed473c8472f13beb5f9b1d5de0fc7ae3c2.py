"""Reviewed capacity-forced page cuts; frozen exact page text guards every override."""
import _ptp_source_config_943f422ec3 as _ptp_config
from pathlib import Path
import json
import hashlib
WORK = Path(__file__).resolve().parent
CUTS = _ptp_config.value('cuts_9a2a569355')
if __name__ == '__main__':
    pages = {p['key']: p for p in json.loads((WORK / 'scripts_ready/page_layout_audit.json').read_text('utf-8'))}
    frozen = json.loads((WORK / 'scripts_ready/frozen_wording.json').read_text('utf-8'))
    by_key = {(r['member'], r.get('instruction')): r for r in frozen if r['kind'] == 'message'}
    result = {}
    for key, anchors in CUTS.items():
        page = pages[key]
        visible = ''.join((r['text'] for r in page['lines']))
        raw = ''.join((by_key[m, i]['text'].replace('\n', '') for m, i, _ in page['segments']))
        offsets = []
        cursor = 0
        for anchor in anchors:
            assert visible.count(anchor) == 1, (key, anchor, visible)
            end = visible.index(anchor) + len(anchor)
            assert cursor < end <= len(visible), (key, anchor)
            if end < len(visible):
                offsets.append(end)
            cursor = end
        result[key] = {'raw_sha256': hashlib.sha256(raw.encode('utf-8')).hexdigest(), 'visible': visible, 'visible_cuts': offsets, 'reason': '逐页语义复核：容量必需断行，保留完整姓名、术语和紧密短语；无行长平衡目标'}
    (WORK / 'layout_overrides.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Reviewed exact page overrides', len(result))
