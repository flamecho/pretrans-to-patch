raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import json, urllib.request, base64, hashlib, time
w = Path(__file__).parent
headers = {'User-Agent': 'Codex-Garnet-PSP-font-source'}

def fetch(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=45) as r:
                return r.read()
        except Exception as ex:
            print('network retry', attempt + 1, url, str(ex)[:100], flush=True)
    raise RuntimeError(url)
base = 'https://api.github.com/repos/adobe-fonts/source-han-serif'
sha = '7889f11bf31170b5d092a083b357c8c8130f89e0'
items = json.loads(fetch(base + f'/contents/OTF/SimplifiedChinese?ref={sha}'))
root = json.loads(fetch(base + f'/contents?ref={sha}'))
files = [i for i in items if i['name'] in ['SourceHanSerifSC-Regular.otf', 'SourceHanSerifSC-Medium.otf']]
files += [i for i in root if i['name'] in ['LICENSE.txt', 'README.md']]
assert len(files) == 4
out = Path(_ptp_config.value('input_f999c5ce35'))
out.mkdir(exist_ok=True)
manifest = {'repository': 'https://github.com/adobe-fonts/source-han-serif', 'commit': sha, 'files': []}
for info in files:
    dest = out / info['name']
    if dest.exists():
        b = dest.read_bytes()
    else:
        obj = json.loads(fetch(base + '/git/blobs/' + info['sha']))
        assert obj['encoding'] == 'base64'
        b = base64.b64decode(obj['content'])
    assert len(b) == info['size']
    gitsha = hashlib.sha1(f'blob {len(b)}\x00'.encode() + b).hexdigest()
    assert gitsha == info['sha']
    if not dest.exists():
        dest.write_bytes(b)
    manifest['files'].append(dict(name=info['name'], bytes=len(b), sha256=hashlib.sha256(b).hexdigest(), git_blob_sha1=gitsha, url=info['download_url'], download_route=base + '/git/blobs/' + info['sha']))
    print('verified', info['name'], len(b), flush=True)
(out / 'source_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
(w / 'font_source.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
print(out)
