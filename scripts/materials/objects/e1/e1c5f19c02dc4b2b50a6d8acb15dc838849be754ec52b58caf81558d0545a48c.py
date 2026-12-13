raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress
report = json.loads((REPORT / 'font-whiteness-preview-v3.json').read_text(encoding='utf8'))
selected = [row for row in report['samples'] if row['level'] == 'moderate']
for row in selected:
    from PIL import Image
    assert hashlib.sha256(Image.open(row['output_path']).tobytes()).hexdigest() == row['output_mask_sha256']
save(REPORT / 'approved-font-preview-v3.json', {'approval': '用户回复“可以”，对应此前明确建议的第三行“提白”效果。', 'recorded_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'font': 'Source Han Sans SC Regular 400', 'gamma': 0.65, 'lut_sha256': selected[0]['lut_sha256'], 'samples': selected, 'preview_outputs': report['outputs'], 'permission': '正式字库及PC汉化补丁制作；不代表成品验收或清理授权。', 'patch_built': False, 'runtime_tested': False})
stage = json.loads((REPORT / 'current-stage.json').read_text(encoding='utf8'))
stage.update(stage='producing_native_PC_patch', font_preview_approved=True, approved_whiteness='moderate gamma0.65 coverage LUT')
save(REPORT / 'current-stage.json', stage)
progress(_ptp_config.value('text_data_ce79199303'))
print('Approved font preview recorded.')
