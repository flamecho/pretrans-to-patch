"""Preserve voiced-default branches for the localized default name."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import hashlib
import json
import zipfile
import UnityPy
from volonte_ui import localize_default_condition
from unity_addressables_catalog import patch_catalog
root = Path(__file__).resolve().parents[1]
w = root / _ptp_config.value('input_2d60a893d0')
source = w / 'repair_v0.5.0.zip'
out = w / 'repair_v0.5.1.zip'
prefix = 'atmosphere/contents/0100B1C01E09C000/romfs/'
with zipfile.ZipFile(source) as z:
    payload = {n[len(prefix):]: z.read(n) for n in z.namelist() if n.startswith(prefix)}
    other = {n: z.read(n) for n in z.namelist() if not n.startswith(prefix)}
name = next((n for n in payload if '/naninovel-scripts_' in n))
env = UnityPy.load(payload[name])
changed = 0
for obj in env.objects:
    if obj.type.name != 'MonoBehaviour':
        continue
    d = obj.read_typetree()
    count = localize_default_condition(d)
    if count:
        obj.save_typetree(d)
        changed += count
assert changed == 116
payload[name] = next(iter(env.files.values())).save(packer='original')
catalog_name = 'Data/StreamingAssets/aa/catalog.json'
catalog, proof = patch_catalog((w / 'resources' / catalog_name).read_bytes(), payload, {n: (w / 'resources' / n).read_bytes() for n in payload if n.endswith('.bundle')})
payload[catalog_name] = catalog
report = json.loads(other['校验报告.json'])
report['patch_version'] = '0.5.1'
report['counts']['default_name_voice_conditions'] = 116
report['addressables_catalog_repair'] = proof
report['notes'].append('116 处默认名语音判断增加中文默认名，同时保留原日文与 Fiena 判断；自定义姓名分支保持原样')
other['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
text = other['安装说明.txt'].decode('utf-8').replace('v0.5.0', 'v0.5.1')
other['安装说明.txt'] = (text + '116 处默认名语音判断同步识别中文默认名，并继续兼容旧存档的日文默认名。\n').encode('utf-8')
other['SHA256SUMS.txt'] = ''.join((hashlib.sha256(b).hexdigest() + '  ' + prefix + n + '\n' for n, b in payload.items())).encode('ascii')
with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED) as z:
    for n, b in payload.items():
        z.writestr(prefix + n, b)
    for n, b in other.items():
        z.writestr(n, b)
print('Default-name branches retained', changed, 'candidate', out, flush=True)
