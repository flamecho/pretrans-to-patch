"""Shared paths, dependencies and audit helpers for this exact PC source build."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e88f288efb as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import json
import sys
ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'source/The_Hand_of_the_Crownbearer_Data'
ANALYSIS = ROOT / 'analysis'
SKILL = Path(_ptp_config.value('input_8dc0935092'))
EXTRACTION = Path(_ptp_config.value('input_0eef17d500'))
FONTS = Path(_ptp_config.value('input_32a0b33910'))
for name in ('cp313-win_amd64', 'py3-none-any'):
    sys.path.insert(0, str(SKILL / 'dependencies/python' / name))
sys.path.append(_ptp_config.value('input_e5e1c06dbf'))

def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def sha(value):
    return hashlib.sha256(value if isinstance(value, bytes) else Path(value).read_bytes()).hexdigest()

def decode(value):
    return bytes(value).decode('utf-8') if isinstance(value, list) else value

def progress(title, lines):
    text = '\n\n## 2026-12-07 · ' + title + '\n\n' + '\n'.join(('- ' + line for line in lines)) + '\n'
    for path in (ROOT / '进度记录.md', Path(_ptp_config.value('input_c63d178070'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(text)
if __name__ == '__main__':
    report = load(ROOT / 'font_preview/font-preview-report.json')
    approval = {'approved': True, 'date': '2026-12-07', 'user_message': '可以', 'scope': 'Five font groups shown in the actual Unity font preview', 'preview_sha256': sha(ROOT / 'font_preview/font-comparison-native.png'), 'sample_assets_sha256': report['sample_assets_sha256'], 'preview_report_sha256': sha(ROOT / 'font_preview/font-preview-report.json'), 'fonts': report['coverage'], 'runtime_tested': False}
    write(ANALYSIS / 'font-approval.json', approval)
    status = load(ANALYSIS / 'current-status.json')
    status.update(phase='ui_translation_and_native_layout_analysis', font_approved=True, font_approval_record=str(ANALYSIS / 'font-approval.json'))
    write(ANALYSIS / 'current-status.json', status)
    progress('字体预览获准，继续补丁制作', ['用户回复“可以”，已绑定五组候选字体、预览图、样本资源和字体哈希，批准台账analysis/font-approval.json。', '继续全部可见文字盘点、译库上下文复核与原生排版分析；源游戏/译库和此前成品保留。', '批准为字体方案及继续制作，尚非最终补丁验收；不启动游戏，runtime_tested:false。'])
    print('Font approval recorded.')
