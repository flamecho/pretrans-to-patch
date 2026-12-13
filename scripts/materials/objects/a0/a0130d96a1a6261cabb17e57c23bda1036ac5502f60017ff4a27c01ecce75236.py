raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import sys, json, re
BASE = Path(_ptp_config.value('input_cac85c60f7'))
REV = Path(_ptp_config.value('input_351fc3ceb9'))
REPORT = Path(_ptp_config.value('input_53c36553ad'))
sys.path.insert(0, str(BASE))
from extract_and_match import decode
now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
defect = {'updated_at': now, 'baseline': 'v0.1.1', 'baseline_exe_sha256': '4218e0d1b747757fb750ecb416b643791ffc3c1a6ef61d5cf8fc8150ba588f36', 'baseline_acceptance_invalidated': True, 'runtime_tested': False, 'source_feedback': 'user screenshot and written report', 'issues': [{'id': 'UI_VAR_STAY', 'status': 'investigating', 'symptom': 'confirmation displays literal [stay]'}, {'id': 'IMAGE_NAMEPLATES', 'status': 'investigating', 'symptom': 'on-screen nameplate bitmaps remain Japanese'}, {'id': 'IMAGE_TEXT_SCOPE', 'status': 'in_progress', 'request': 'translate and edit all non-CG image text'}, {'id': 'PGF_SHARPNESS', 'status': 'preview_pending', 'request': 'sharpen the four selected native PGF faces'}, {'id': 'NAME_SEPARATOR', 'status': 'in_progress', 'request': 'replace person-name = and ＝ with · rendered at fullwidth advance'}], 'work': str(REV), 'cleanup_performed': False}
(REPORT / '修订缺陷台账_20261208.json').write_text(json.dumps(defect, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
p = REPORT / '当前阶段.json'
s = json.loads(p.read_text('utf-8-sig'))
s.update(phase='v0.1.1反馈修订：变量、名札、非CG图片文字、字体锐化、姓名中点', updated_at=now, active_revision_work=str(REV), user_game_acceptance=False, baseline_requires_revision=True)
p.write_text(json.dumps(s, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
msg = _ptp_config.value('text_data_8c2861b05d')
for p in [REPORT / '进度.md', Path(_ptp_config.value('input_8c47770b4a'))]:
    with p.open('a', encoding='utf-8') as f:
        f.write(f'\n- {now} 《おもちゃ箱の国のアリス》PSP：{msg}\n')
decoded = REV / 'system_readable'
decoded.mkdir(exist_ok=True)
found = []
for p in (BASE / 'native_extract/system_tjs').glob('*.tjs'):
    t = decode(p.read_bytes()).rstrip('\x00')
    (decoded / p.name).write_text(t, encoding='utf-8')
    for token in ['[stay]', 'CSV_MSG_MESSAGE', 'CSV_RELATE_NAME_CHARA', 'replaceAll', 'replace(']:
        for m in list(re.finditer(re.escape(token), t))[:6]:
            found.append({'file': p.name, 'token': token, 'at': m.start(), 'context': t[max(0, m.start() - 180):m.end() + 240]})
(REV / 'system_trace.json').write_text(json.dumps(found, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
for r in found:
    if r['token'] in ['[stay]', 'CSV_MSG_MESSAGE', 'CSV_RELATE_NAME_CHARA']:
        print(r)
from rebuild_cpk import CPK
inventory = {}
for name in ['image_resident.cpk', 'subimage.cpk']:
    a = CPK(str(BASE / 'native_extract' / name))
    try:
        inventory[name] = [{k: e[k] for k in ('name', 'FileSize', 'ExtractSize', 'offset')} for e in a.entries]
        print(name, 'members', len(a.entries), 'first', [(e['name'], e['ExtractSize']) for e in a.entries[:18]])
    finally:
        a.f.close()
(REV / 'image_archive_inventory.json').write_text(json.dumps(inventory, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print('targeted source trace', len(found))
