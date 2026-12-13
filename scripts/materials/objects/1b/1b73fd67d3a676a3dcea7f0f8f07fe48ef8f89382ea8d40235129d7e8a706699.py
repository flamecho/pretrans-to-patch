"""Write the final report from the validated derivative metrics."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
W = Path(__file__).resolve().parent
R = W.parent / '解析报告'
E = R / '[JP]Luckydog1+badegg_提取记录_20261211'
M = json.loads((E / 'metrics.json').read_text(encoding='utf-8'))
V = json.loads((E / 'reading_projection_validation.json').read_text(encoding='utf-8'))
assert M['output_sha256'] == V['text_sha256'] and V['status'] == 'PASS'
text = _ptp_config.value('input_f6a4426242')
text = text.replace('@TXT_HASH@', M['output_sha256'])
(R / '[JP]Luckydog1+badegg_提取报告.md').write_text(text, encoding='utf-8', newline='\n')
print('Updated final report; rows=36373; text_sha256=' + M['output_sha256'])
