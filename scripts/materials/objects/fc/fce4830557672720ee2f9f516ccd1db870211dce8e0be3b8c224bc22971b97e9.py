raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
for name in ['story_candidate_message_contexts.json', 'story_db_match_review.json']:
    d = json.loads((Path(_ptp_config.value('input_96ac7155c9')) / name).read_text(encoding='utf-8'))
    print(name, 'n', len(d))
    for x in d[:2]:
        print(json.dumps(x, ensure_ascii=True)[:2200])
