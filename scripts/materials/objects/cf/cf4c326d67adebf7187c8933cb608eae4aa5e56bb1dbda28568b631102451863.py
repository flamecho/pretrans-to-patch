raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from datetime import datetime
import hashlib
import json
import re
ROOT = Path(__file__).resolve().parents[1]
NS = Path(_ptp_config.value('input_3ab55fefad'))
REPORT = ROOT / '解析报告'
now = datetime.now().astimezone()
stamp = now.isoformat(sep=' ', timespec='seconds')
files = [('魔女と亡霊のヴォロンテ_简体中文修复候选_v0.6.1.zip', ROOT / _ptp_config.value('input_67dbe8559e')), ('Vinculum Hearts ～アイリス魔法学園～_简体中文修复候选_v0.2.1.zip', ROOT / _ptp_config.value('input_3583c50053'))]
receipts = {}
for name, path in files:
    proof = json.loads(path.read_text('utf-8'))
    payload = (NS / name).read_bytes()
    expected = proof.get('sha256', proof.get('zip_sha256'))
    assert hashlib.sha256(payload).hexdigest() == expected
    receipts[name] = proof
index = f"# 修复候选索引\n\n更新：{stamp}{_ptp_config.value('input_9ae7ab60d9')}"
for name, proof in receipts.items():
    index += '\n- `' + name + '`，SHA-256 `' + proof.get('sha256', proof.get('zip_sha256')) + '`。\n'
(NS / '20261121_修复候选索引.md').write_text(index, encoding='utf-8')
warning = _ptp_config.value('text_data_7b48aae8e3')
for name in ('[NS-JP]Vinculum Hearts ～アイリス魔法学園～_解析报告.md', '神凪ノ杜 五月雨綴り_解析报告.md', '猛獣使いと王子様_Flower＆Snow_汉化补丁验收.md', '猛獣たちとお姫様_汉化补丁验收.md'):
    path = REPORT / name
    if path.exists():
        text = path.read_text('utf-8-sig')
        if warning not in text:
            path.write_text(warning + text, encoding='utf-8')
tracker = REPORT / '20261121_用户反馈修复台账.md'
text = tracker.read_text('utf-8')
marker = '## 最新候选与新增反馈'
section = f"{marker}\n\n记录时间：{stamp}{_ptp_config.value('text_data_75e418af5c')}"
if marker in text:
    text = text[:text.index(marker)].rstrip() + '\n\n' + section
else:
    text += '\n' + section
tracker.write_text(text, encoding='utf-8')
batch = Path(_ptp_config.value('input_f219cf4590'))
text = batch.read_text('utf-8')
text = text.replace(_ptp_config.value('original_text_9f57ac8448'), _ptp_config.value('replacement_text_36ea2a0644'))
marker = '## 修复优先检查点'
section = f"{marker}\n\n- 更新：{stamp}{_ptp_config.value('input_edb22f35b9')}"
if marker in text:
    start = text.index(marker)
    end = text.find('\n## ', start + len(marker))
    text = text[:start] + section + (text[end + 1:] if end >= 0 else '')
else:
    text = text.replace('## 已核实的成果', section + '## 已核实的成果', 1)
batch.write_text(text, encoding='utf-8')
status = _ptp_config.value('text_data_316e793e84')
(ROOT / '任务进度状态.txt').write_text(status, encoding='utf-8')
with Path(_ptp_config.value('input_c5eebc9f4c')).open('a', encoding='utf-8') as f:
    f.write('\n- ' + stamp + '：' + status + '\n')
print('Latest candidate/status files verified and persisted', stamp)
