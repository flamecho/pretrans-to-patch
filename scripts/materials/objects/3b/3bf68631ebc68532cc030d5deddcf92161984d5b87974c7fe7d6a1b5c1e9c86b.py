"""Record the user's font approval and pin the accepted sample evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2e42e111e8 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
checkpoint = Path(_ptp_config.value('input_c9e44874ea'))
record = HERE / 'FONT_APPROVAL_USER_RECORD.json'
assert not record.exists(), 'Inspect an existing approval record before resuming'
evidence = json.loads(checkpoint.read_text('utf-8-sig'))
for row in evidence['samples']:
    for key, expected in (('durable_preview_png', 'preview_sha256'), ('durable_sample_ffu', 'sample_ffu_sha256')):
        assert hashlib.sha256(Path(row[key]).read_bytes()).hexdigest() == row[expected]
stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
approval = {'recorded': stamp, 'user_text': '可以', 'font_preview_approved': True, 'checkpoint': str(checkpoint), 'checkpoint_sha256': hashlib.sha256(checkpoint.read_bytes()).hexdigest(), 'scope': 'Proceed with all three actual ten-character font comparisons already shown', 'runtime_tested': False, 'final_acceptance': False}
record.write_text(json.dumps(approval, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
state = {'stop': False, 'font_approved': True, 'phase': '三组字体已确认，正在盘点全部脚本、系统表和原生显示入口；本轮补丁制作进行中'}
(HERE / 'progress-state.json').write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
line = f"\n- {stamp}{_ptp_config.value('text_data_be4472996a')}"
for path in (HERE / '进度.md', Path(_ptp_config.value('input_0fbe38a8a0'))):
    with path.open('a', encoding='utf-8') as stream:
        stream.write(line)
print(json.dumps(approval, ensure_ascii=False, indent=2))
