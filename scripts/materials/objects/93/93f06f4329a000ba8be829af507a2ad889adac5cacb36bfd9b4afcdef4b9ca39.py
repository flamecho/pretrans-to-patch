raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from datetime import datetime
import json
ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / '解析报告'
stamp = datetime.now().astimezone().isoformat(sep=' ', timespec='seconds')
warning = _ptp_config.value('text_data_c4fc26eae6')
names = ['BLACK WOLVES SAGA -Weiβ und Schwarz-_解析报告.md', 'Glass Heart Princess -for Nintendo Switch-_解析报告.md', '[NS-JP]DistortedCode ―生者の残り香―_汉化补丁验证_20261121.md', '[NS-JP]魔女と亡霊のヴォロンテ_解析报告.md', '死神と少女_汉化构建检查点.md', '闇色の魔珠_汉化构建检查点.md', 'ソラユメ_汉化补丁验收.md', '戦場の円舞曲_汉化补丁验收.md']
for name in names:
    p = REPORT / name
    if not p.exists():
        continue
    text = p.read_text('utf-8-sig')
    if not text.startswith(warning):
        p.write_text(warning + text, encoding='utf-8')
p = REPORT / '20261121_用户反馈修复台账.md'
s = p.read_text('utf-8')
marker = '## 第一轮确认的根因及候选'
if marker not in s:
    s += '\n' + marker + '\n\n'
    s += _ptp_config.value('text_data_c19f9e0352')
    s += _ptp_config.value('text_data_fc4b8d9c1c')
    s += _ptp_config.value('text_data_9dd23e16af')
    s += _ptp_config.value('text_data_f8077f25a9')
    p.write_text(s, encoding='utf-8')
log = Path(_ptp_config.value('input_ab840b30c8'))
with log.open('a', encoding='utf-8') as f:
    f.write('\n- ' + stamp + _ptp_config.value('text_data_673a65d597'))
print('Checkpoint persisted', stamp)
