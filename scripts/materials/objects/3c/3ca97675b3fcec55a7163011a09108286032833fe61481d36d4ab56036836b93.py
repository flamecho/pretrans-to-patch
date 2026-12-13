raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import base64
import hashlib
import json
import sys
from project import *

def fetch(url):
    request = Request(url, headers={'User-Agent': 'TYB-local-font-preview/1.0', 'Accept': 'application/vnd.github+json'})
    with urlopen(request, timeout=30) as response:
        return response.read()

def main():
    folder = FONTS / 'TYB_MAIN_ChillRound_official_20261204'
    folder.mkdir(exist_ok=True)
    base = 'https://api.github.com/repos/Warren2060/ChillRound'
    cached_tree = FONTS / 'TYB_MAIN_ChillRound_v3.200_20261204/official_repository_tree.json'
    if cached_tree.exists():
        tree_data = json.loads(cached_tree.read_text('utf-8'))
    else:
        info = json.loads(fetch(base))
        tree_data = json.loads(fetch(base + f"/git/trees/{info['default_branch']}?recursive=1"))
    save(folder / 'official_repository_tree.json', tree_data)
    files = [item for item in tree_data['tree'] if item['type'] == 'blob' and (item['path'] == 'ChillRound/ChillRoundF.ttf' or item['path'].lower() in {'license', 'license.txt', 'readme.md'})]
    provenance = {'repository': 'https://github.com/Warren2060/ChillRound', 'tree_sha': tree_data['sha'], 'downloaded_files': [], 'raw_host_status': 'raw.githubusercontent.com DNS resolution failed; downloaded exact Git blobs through api.github.com'}
    for item in files:
        url = base + f"/git/blobs/{item['sha']}"
        blob = json.loads(fetch(url))
        assert blob['encoding'] == 'base64'
        data = base64.b64decode(blob['content'])
        blob_sha = hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\x00' + data).hexdigest()
        assert blob_sha == item['sha'], (item['path'], 'Git blob mismatch')
        destination = folder / item['path'].split('/')[-1]
        if destination.exists():
            assert destination.read_bytes() == data
        else:
            destination.write_bytes(data)
        provenance['downloaded_files'].append({'repository_path': item['path'], 'url': url, 'local_path': str(destination), 'git_blob_sha1': blob_sha, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        print(item['path'], len(data), flush=True)
    save(folder / 'FONT_PROVENANCE.json', provenance)
    save(DURABLE / '候选字体来源.json', provenance)
    log(_ptp_config.value('text_data_f809ddf684'))
if __name__ == '__main__':
    main()
