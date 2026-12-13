raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
from fontTools.ttLib import TTFont
import json, urllib.request
for p in Path(_ptp_config.value('input_62363b10a0')).glob('LXGWWenKai*.ttf'):
    f = TTFont(p)
    print(p.name, [(i, list(dict.fromkeys((x.toUnicode() for x in f['name'].names if x.nameID == i)))) for i in (1, 2, 5)], 'weight', f['OS/2'].usWeightClass)
u = 'https://api.github.com/repos/lxgw/LxgwWenKai/releases/latest'
req = urllib.request.Request(u, headers={'User-Agent': 'font-audit'})
with urllib.request.urlopen(req, timeout=30) as r:
    d = json.load(r)
print(json.dumps({'tag_name': d['tag_name'], 'html_url': d['html_url'], 'assets': [{'name': x['name'], 'size': x['size'], 'url': x['browser_download_url']} for x in d['assets']]}, ensure_ascii=False, indent=2))
