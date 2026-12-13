raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import hashlib
import json
import zipfile
from vinculum_choice_headers import patch
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_88d7dc4bf7')
prefix = 'atmosphere/contents/0100AD300B786000/romfs/'
with zipfile.ZipFile(w / 'repair_v0.2.0.zip') as z:
    payload = {n[len(prefix):]: z.read(n) for n in z.namelist() if n.startswith(prefix)}
    other = {n: z.read(n) for n in z.namelist() if not n.startswith(prefix)}
audit = []
for name in list(payload):
    if not name.endswith('.CSR'):
        continue
    payload[name], proof = patch(payload[name], name)
    audit.extend(proof)
assert len(audit) == 48
report = json.loads(other['校验报告.json'])
report['patch_version'] = '0.2.1'
report['choice_heading_translations'] = audit
other['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
other['选择栏标题补译.json'] = json.dumps(audit, ensure_ascii=False, indent=2).encode('utf-8')
other['安装说明.txt'] = other['安装说明.txt'].decode('utf-8').replace('v0.2.0', 'v0.2.1').encode('utf-8')
other['SHA256SUMS.txt'] = ''.join((hashlib.sha256(b).hexdigest() + '  ' + prefix + n + '\n' for n, b in payload.items())).encode('ascii')
out = w / 'repair_v0.2.1.zip'
with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED) as z:
    for name, data in payload.items():
        z.writestr(prefix + name, data)
    for name, data in other.items():
        z.writestr(name, data)
print('Native choice headings translated', len(audit), 'candidate', out, flush=True)
