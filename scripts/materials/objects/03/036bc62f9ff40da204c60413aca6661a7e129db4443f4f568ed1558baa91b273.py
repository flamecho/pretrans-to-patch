raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, json, re, hashlib, urllib.request
w = Path(_ptp_config.value('input_87c8bd347b'))
sys.path.insert(0, _ptp_config.value('input_3f6f2f3e00'))
from fontTools.ttLib import TTFont
from garnet_font import Font
rows = json.loads((w / 'intake/database_rows.json').read_text(encoding='utf8'))
needed = {c for r in rows for c in r['target'] or '' if c.isprintable() and (not c.isspace())}
src = set(json.loads((w / 'intake/source_character_set.json').read_text(encoding='utf8')))
src = {c for c in src if c.isprintable() and (not c.isspace()) and (not 57344 <= ord(c) <= 63743)}
native = Font((w / 'font_original.uf').read_bytes())
nchars = {key.to_bytes(1 if key < 256 else 2, 'big').decode('cp932') for key in native.mapping}
for p in [Path(_ptp_config.value('input_bfc8d291b4')), Path(_ptp_config.value('input_09ee75b28e')), Path(_ptp_config.value('input_d045763708'))]:
    f = TTFont(p)
    cm = f.getBestCmap()
    print(p.name, 'version', f['name'].getDebugName(5), 'weight', f['OS/2'].usWeightClass, 'maps', len(cm))
    print({k: dict(count=len(v), missing=''.join(sorted((c for c in v if ord(c) not in cm or cm[ord(c)] == '.notdef')))) for k, v in [('db', needed), ('script', src), ('native', nchars)]}, flush=True)
headers = {'User-Agent': 'Garnet-PSP-Font-Preview'}
for repo in ['Warren2060/ChillJinshuSong', 'lxgw/LxgwNeoXiZhi-Screen']:
    req = urllib.request.Request('https://api.github.com/repos/' + repo + '/git/trees/main?recursive=1', headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            tree = json.load(r)
        assert not tree.get('truncated')
        (w / (repo.split('/')[-1] + '_official_tree.json')).write_text(json.dumps(tree, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print('REPO', repo, 'tree', tree['sha'])
        print([{k: i[k] for k in ['path', 'sha', 'size'] if k in i} for i in tree['tree'] if any((s in i['path'].lower() for s in ['license', 'medium', 'regular', 'screen.ttf', 'readme']))][:40], flush=True)
    except Exception as e:
        print('REPO_ERROR', repo, str(e), flush=True)
