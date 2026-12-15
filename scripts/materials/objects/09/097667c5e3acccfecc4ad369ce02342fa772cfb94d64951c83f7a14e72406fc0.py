"""Freeze official font release/notice metadata, preserving shared files."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from datetime import datetime, timezone, timedelta
import urllib.request
import base64
import json
import shutil
from fontTools.ttLib import TTFont
from project import *
DEST = ROOT / 'resources/fonts/Kannagi_candidates_20261205'

def fetch(url):
    if url.startswith('https://raw.githubusercontent.com/'):
        owner, repo, ref, path = url.removeprefix('https://raw.githubusercontent.com/').split('/', 3)
        api = f'https://api.github.com/repos/{owner}/{repo}/contents/{path}?ref={ref}'
        result = json.loads(fetch(api))
        assert result['encoding'] == 'base64'
        return base64.b64decode(result['content'])
    req = urllib.request.Request(url, headers={'User-Agent': 'local-font-provenance/1.0'})
    with urllib.request.urlopen(req, timeout=90) as response:
        return response.read()

def put(name, blob):
    path = DEST / name
    if path.exists():
        assert path.read_bytes() == blob, path
    else:
        path.write_bytes(blob)
    return {'path': str(path), 'sha256': digest(blob), 'bytes': len(blob)}

def main():
    DEST.mkdir(parents=True, exist_ok=True)
    release = json.loads(fetch('https://api.github.com/repos/lxgw/LxgwNeoZhiSong/releases/tags/v1.071'))
    save(DEST / 'NeoZhiSong_release.json', release)
    asset = next((a for a in release['assets'] if a['name'] == 'LXGWNeoZhiSong.ttf'))
    cached = DEST / 'LXGWNeoZhiSong-v1.071.ttf'
    font = cached.read_bytes() if cached.exists() else fetch(asset['browser_download_url'])
    row = put('LXGWNeoZhiSong-v1.071.ttf', font)
    assert row['sha256'] == file_sha(ROOT / 'resources/fonts/霞鹜新致宋/LXGWNeoZhiSong-v1.071.ttf')
    if asset.get('digest'):
        assert asset['digest'] == 'sha256:' + row['sha256']
    notices = []
    for name in ('LICENSE.md', 'LICENSE_CHS.md', 'README.md'):
        url = 'https://raw.githubusercontent.com/lxgw/LxgwNeoZhiSong/v1.071/' + name
        notices.append(dict(put('NeoZhiSong_' + name, fetch(url)), url=url))
    url = 'https://raw.githubusercontent.com/lxgw/lxgw/main/documents/xizhi_embedding_instructions.md'
    notices.append(dict(put('NeoZhiSong_embedding_instructions.md', fetch(url)), url=url))
    sans = ROOT / 'resources/fonts/source-han-sans/SourceHanSansSC-Regular.otf'
    sans_data = sans.read_bytes()
    sans_row = put(sans.name, sans_data)
    for name in ('LICENSE.txt', 'README.md'):
        url = 'https://raw.githubusercontent.com/adobe-fonts/source-han-sans/release/' + name
        notices.append(dict(put('SourceHanSans_' + name, fetch(url)), url=url))
    rows = []
    for rec, kind in [(row, 'CJK serif candidate'), (sans_row, 'Latin companion candidate')]:
        f = TTFont(rec['path'])
        rows.append(dict(rec, role=kind, family=f['name'].getDebugName(1), full_name=f['name'].getDebugName(4), version=f['name'].getDebugName(5), weight=f['OS/2'].usWeightClass, cmap_count=len(f.getBestCmap())))
        f.close()
    report = {'fonts': rows, 'serif_source': asset['browser_download_url'], 'serif_release': release['html_url'], 'serif_license': 'IPA Font License 1.0', 'sans_source': 'https://github.com/adobe-fonts/source-han-sans', 'sans_license': 'SIL Open Font License 1.1', 'notices': notices, 'checked_at': datetime.now(timezone(timedelta(hours=8))).isoformat(), 'serif_embedding_requires_original_IPA_restoration_option': True}
    save(DEST / '来源与授权.json', report)
    save(REPORT / '字体来源与授权.json', report)
    progress('候选字体及官方授权已保存在共享字体目录；新致宋用于主字形，思源黑体用于原Greco数字/西文字形的对照评估。')
if __name__ == '__main__':
    main()
