import _ptp_source_config_b7539fcd08 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys
ROOT = Path(_ptp_config.value('input_4908f4726f'))
WORK = ROOT / _ptp_config.value('input_71eccacb1b')
REPORT = ROOT / '解析报告/[NS-JP]数乱digit_补译字体排版_20261206'
sys.path.insert(0, str(ROOT / 'tools'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def progress(message):
    text = f'\n- {now()}《数乱digit》：{message}\n'
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_7e10eb55bd'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(text)

def approve():
    manifest_path = REPORT / 'font-preview-manifest-r2-bold700.json'
    manifest = json.loads(manifest_path.read_text('utf-8'))
    for profile in manifest['profiles']:
        assert sha(Path(profile['sample_atlas_path']).read_bytes()) == profile['sample_atlas_sha256']
        assert sha(Path(profile['font_metadata']['path']).read_bytes()) == profile['font_metadata']['sha256']
    save(REPORT / 'font-preview-approval.json', {'approved_at_record': now(), 'user_message': '可以', 'approval_scope': 'r2 Bold700 dialogue and other three displayed font profiles; full-font bake and patch production authorized', 'manifest': str(manifest_path), 'manifest_sha256': sha(manifest_path.read_bytes()), 'final_release_accepted': False, 'runtime_tested': False})
    state_path = REPORT / 'task-state.json'
    state = json.loads(state_path.read_text('utf-8'))
    state.update(status='APPROVED_FONT_BUILD_AND_TRANSLATION_LAYOUT_REVISION_IN_PROGRESS', recorded_at=now(), font_preview_approved=True)
    save(state_path, state)
    progress('用户已确认r2正文Bold700及其余三套已展示字体方案；已核验预览及字体哈希并记录制作授权。开始原生消费者核查、补译修正和软换行调整；最终补丁尚未验收。')
if __name__ == '__main__':
    approve()
