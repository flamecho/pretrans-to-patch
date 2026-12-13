raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import urllib.request, json
w = Path(__file__).parent
headers = {'User-Agent': 'Garnet-PSP-font-reselect-v7'}

def get(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers=headers), timeout=40) as r:
        return json.load(r)
for repo, branch in [('ButTaiwan/genryu-font', 'master')]:
    tree = get('https://api.github.com/repos/' + repo + '/git/trees/' + branch + '?recursive=1')
    assert not tree.get('truncated')
    (w / 'genryu_official_tree_v7.json').write_text(json.dumps(tree, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(repo, tree['sha'])
    print([{k: v[k] for k in ['path', 'sha', 'size'] if k in v} for v in tree['tree'] if v['path'].startswith('otf/JP/') and v['path'].endswith('.otf')])
r = get('https://api.github.com/repos/lxgw/LxgwNeoXiZhi-Screen/releases?per_page=5')
(w / 'neo_screen_releases_v7.json').write_text(json.dumps(r, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
for a in r:
    print('release', a['tag_name'], a['id'], [{k: f.get(k) for k in ['id', 'name', 'size', 'digest', 'browser_download_url']} for f in a['assets'] if 'ZhiSong' in f['name']])
