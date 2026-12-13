raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import hashlib
import json
import zipfile
from unity_addressables_catalog import patch_catalog
from volonte_tmp_consumers import patch
root = Path(__file__).resolve().parents[1]
w = root / _ptp_config.value('input_89102a2d83')
prefix = 'atmosphere/contents/0100B1C01E09C000/romfs/'
with zipfile.ZipFile(w / 'repair_v0.5.1.zip') as z:
    payload = {n[len(prefix):]: z.read(n) for n in z.namelist() if n.startswith(prefix)}
    other = {n: z.read(n) for n in z.namelist() if not n.startswith(prefix)}
audit = []
for name in list(payload):
    if not name.endswith('.bundle') or 'naninovel-scripts_' in name:
        continue
    payload[name], proof = patch(payload[name], name)
    audit.extend(proof)
catalog_name = 'Data/StreamingAssets/aa/catalog.json'
payload[catalog_name], proof = patch_catalog((w / 'resources' / catalog_name).read_bytes(), payload, {n: (w / 'resources' / n).read_bytes() for n in payload if n.endswith('.bundle')})
report = json.loads(other['校验报告.json'])
report['patch_version'] = '0.6.1'
report['addressables_catalog_repair'] = proof
report['tmp_consumer_repair'] = audit
report['dialogue_size_request'] = {'previous_candidate': '0.6.0', 'previous_font_size': 48.0, 'multiplier': 1.5, 'font_size': 72.0, 'base_source_font_size': 40.0}
report['notes'].extend(['菜单实际引用的 Inter/Lancelot 等字体不含中文字形；全部实际 TMP 文本组件改用完整霞鹜文楷及配套 SDF 材质，保留布局与字号', '按用户最新要求，以当前修复候选48为基准放大1.5倍至72；两个日文正文打印器均调整，保留实际文字框、自动换行与原生Page溢出模式'])
other['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
other['字体引用与字号修复.json'] = json.dumps(audit, ensure_ascii=False, indent=2).encode('utf-8')
other['安装说明.txt'] = (other['安装说明.txt'].decode('utf-8').replace('v0.5.1', 'v0.6.1') + '修复菜单中文使用拉丁字体导致方块的问题；依用户最新要求，以当前候选48为基准放大1.5倍至72，保持原生自动换行和分页。\n').encode('utf-8')
other['SHA256SUMS.txt'] = ''.join((hashlib.sha256(b).hexdigest() + '  ' + prefix + n + '\n' for n, b in payload.items())).encode('ascii')
out = w / 'repair_v0.6.1.zip'
with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED) as z:
    for n, b in payload.items():
        z.writestr(prefix + n, b)
    for n, b in other.items():
        z.writestr(n, b)
print('TMP consumers updated', len(audit), 'body printers', sum((bool(r['body_role']) for r in audit)), 'output', out, flush=True)
