from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import base64
import concurrent.futures
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
ROOT = Path(__file__).resolve().parent / 'candidates'
SPECS = [('lxgw/yozai-font', 'v0.868', 'Yozai-Medium.ttf'), ('lxgw/975Yuan', '26.07.26', 'LXGW975YuanSC-500W.ttf')]

def request(url):
    return urlopen(Request(url, headers={'User-Agent': 'Local-font-audit'}), timeout=40)

def download(spec):
    repo, tag, filename = spec
    folder = ROOT / repo.split('/')[-1]
    folder.mkdir(parents=True, exist_ok=True)
    with request(f'https://api.github.com/repos/{repo}/releases/tags/{tag}') as r:
        release = json.load(r)
    asset = next((a for a in release['assets'] if a['name'] == filename))
    path = folder / filename
    if not path.exists() or path.stat().st_size != asset['size']:
        with request(asset['browser_download_url']) as r:
            data = r.read()
        assert len(data) == asset['size']
        path.write_bytes(data)
    with request(f'https://api.github.com/repos/{repo}/contents') as r:
        entries = json.load(r)
    documents = []
    for entry in entries:
        if entry['type'] != 'file' or not any((k in entry['name'].lower() for k in ['license', 'readme', 'ofl', 'copying'])):
            continue
        with request(entry['url']) as r:
            obj = json.load(r)
        data = base64.b64decode(obj['content'])
        assert hashlib.sha1(f'blob {len(data)}\x00'.encode() + data).hexdigest() == entry['sha']
        (folder / entry['name']).write_bytes(data)
        documents.append({'name': entry['name'], 'git_blob': entry['sha'], 'url': entry['html_url']})
    provenance = {'repository': f'https://github.com/{repo}', 'release': tag, 'download_url': asset['browser_download_url'], 'file': filename, 'size': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'published_digest': asset.get('digest'), 'documents': documents}
    if provenance['published_digest']:
        assert provenance['published_digest'] == 'sha256:' + provenance['sha256']
    (folder / 'font_provenance.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    return provenance
if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(download, spec) for spec in SPECS]
        for future in futures:
            try:
                print(json.dumps(future.result(), ensure_ascii=False))
            except Exception as exc:
                print(type(exc).__name__, str(exc))
