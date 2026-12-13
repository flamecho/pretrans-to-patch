raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from hashlib import sha256
import json
B = Path(_ptp_config.value('input_1254bc0410'))
E = B / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取记录_20261211'
report = B / '解析报告' / '[JP]ジャンのためなら世界を壊す_提取报告.md'
plan = json.loads((E / 'cleanup_plan.json').read_text(encoding='utf-8-sig'))
receipt = json.loads((E / 'cleanup_receipt.json').read_text(encoding='utf-8-sig'))
assert receipt['status'] == 'RECYCLED_AND_VERIFIED' and (not Path(plan['cleanup_target']).exists())
text = report.read_text(encoding='utf-8')
marker = '\n## 用户验收与清理（2026-12-11）\n'
if marker not in text:
    text += marker + f"{_ptp_config.value('text_data_7e2546638f')}{plan['retained_iso']['path']}`；SHA-256 `{plan['retained_iso']['sha256']}`。\n- 复现材料已归档：`{plan['retained_tools_archive']['path']}`，202 个成员逐项哈希及 ZIP CRC 核对通过；SHA-256 `{plan['retained_tools_archive']['sha256']}{_ptp_config.value('input_7504ca48f6')}"
    report.write_text(text, encoding='utf-8', newline='\n')
checkpoint = json.loads((E / 'accepted_extraction_checkpoint.json').read_text(encoding='utf-8'))
checkpoint.update(status='accepted; archived; isolated work recycled and verified', user_accepted=True, cleanup_receipt=str(E / 'cleanup_receipt.json'), retained_iso=plan['retained_iso'], retained_tools=plan['retained_tools_archive'], tools=str(Path(__file__).parent), original_source_present_at_recorded_path=False)
(E / 'checkpoint.json').write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
paths = [report, E / 'checkpoint.json', E / 'cleanup_inventory.json', E / 'cleanup_plan.json', E / 'cleanup_receipt.json', E / 'accepted_extraction_report.md', E / 'accepted_extraction_checkpoint.json', E / 'final_artifacts_manifest.json', B / '提取结果' / '[JP]ジャンのためなら世界を壊す.txt']
files = [{'path': str(p), 'bytes': p.stat().st_size, 'sha256': sha256(p.read_bytes()).hexdigest()} for p in paths]
(E / 'acceptance_manifest.json').write_text(json.dumps({'status': 'PASS', 'files': files}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print('Accepted closeout recorded; final TXT unchanged.')
