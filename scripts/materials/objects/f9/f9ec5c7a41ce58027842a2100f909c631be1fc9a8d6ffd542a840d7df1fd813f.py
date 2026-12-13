raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import shutil
W = Path(__file__).parent
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
coverage = json.loads((OUT / '字体覆盖检查_v1.json').read_text(encoding='utf8'))
native = json.loads((W / 'native_font_checks.json').read_text(encoding='utf8'))
source = json.loads((W / 'font_source.json').read_text(encoding='utf8'))
summary = json.loads((W / 'intake/summary.json').read_text(encoding='utf8'))
shutil.copy2(W / 'font_preview_audit.json', OUT / '字库小样核验_v1.json')
shutil.copy2(W / 'native_font_checks.json', OUT / '原生字库函数核验_v1.json')
shutil.copy2(W / 'font_source.json', OUT / '字体来源与许可记录_v1.json')
report = f"# ガーネット・クレイドル PSP：字体预览 v1\n\n记录时间：{now}{_ptp_config.value('input_1c498a66fa')}{W}{_ptp_config.value('input_4bd48bc300')}"
(OUT / '字体预览说明与当前进度_v1.md').write_text(report, encoding='utf8', newline='\n')
state = dict(updated_at=now, title='Garnet Cradle Portable PSP', title_id='ULJM05858', phase='awaiting_font_preview_approval', font_preview_version='v1', recommended_candidate='B', approved_candidate=None, formal_patch_built=False, runtime_tested=False, resume_from=str(W / 'intake/summary.json'), preview=str(OUT / '字体十字对比_v1.png'), outputs=str(OUT), source_inputs_unchanged=True, remaining=['font approval', 'visible consumer classification', 'translation proofreading and missing UI translations', 'final glyph mapping and full bake', 'branch and voice identity checks', 'soft wrap/layout checks', 'native PSP delta packaging and independent readback'])
(W / 'project_state.json').write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
manifest = []
for p in sorted(OUT.iterdir()):
    if p.is_file() and p.name != '预览交付文件校验_v1.json':
        b = p.read_bytes()
        manifest.append(dict(name=p.name, bytes=len(b), sha256=hashlib.sha256(b).hexdigest()))
(OUT / '预览交付文件校验_v1.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
for item in manifest:
    assert hashlib.sha256((OUT / item['name']).read_bytes()).hexdigest() == item['sha256']
print(json.dumps(dict(state=state, output_files=len(manifest), verified=True), ensure_ascii=False, indent=2))
