raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
for name in ['story_candidate_message_contexts.json', 'story_db_match_review.json', 'translation_match_audit.json']:
    p = Path(_ptp_config.value('input_6d7ce4b0df')) / name
    d = json.loads(p.read_text(encoding='utf-8'))
    print(name, type(d).__name__, list(d.keys())[:20] if isinstance(d, dict) else len(d))
    if isinstance(d, dict):
        for k, v in d.items():
            if isinstance(v, list):
                print('list', k, 'len', len(v), 'first', json.dumps(v[0], ensure_ascii=True)[:1000] if v else None)
                break
