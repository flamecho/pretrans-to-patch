"""Download fixed official font releases and licenses, with provenance."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
from pathlib import Path
import base64
import hashlib
import json
import urllib.request
import zipfile
DEST = Path(_ptp_config.value('input_477c5b7963'))
SOURCES = [('LxgwMarkerGothic', 'v1.013', 'LxgwMarkerGothic-v1.013.zip', '331b98db22a174d06e9a7d554744322ec1879ef3dc1dba37242b3ad74c7d1d0f'), ('LxgwNeoXiHei', 'v1.309', 'LXGWNeoXiHei.ttf', '2e938517d1bb2d23c452829bac6c2830a4577d9eebbad22445c5c4191eb4308f'), ('LxgwNeoXiHei', 'v1.309', 'LXGWNeoXiHeiPlus.ttf', '868d537bbe7ea83a35a249fca829729ead9337828e0c4709f29be2277c117243')]

def fetch(url, target, expected=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        request = urllib.request.Request(url, headers={'User-Agent': 'Codex-font-source-audit'})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=25) as response:
                    payload = response.read()
                break
            except (OSError, TimeoutError) as error:
                print(f'Download attempt {attempt + 1}: {type(error).__name__}', flush=True)
                if attempt == 2:
                    raise
        target.write_bytes(payload)
    payload = target.read_bytes()
    digest = hashlib.sha256(payload).hexdigest()
    if expected and digest != expected:
        raise ValueError(f'Release digest mismatch: {target.name}')
    return {'url': url, 'path': str(target), 'bytes': len(payload), 'sha256': digest, 'release_digest_checked': bool(expected)}
rows = []
for repo, version, name, digest in SOURCES:
    target = DEST / repo / name
    rows.append(fetch(f'https://github.com/lxgw/{repo}/releases/download/{version}/{name}', target, digest))
    if name.endswith('.zip'):
        with zipfile.ZipFile(target) as archive:
            if archive.testzip():
                raise ValueError('Font release ZIP CRC failure')
            for member in archive.infolist():
                if member.is_dir() or not member.filename.lower().endswith(('.ttf', '.otf', '.txt', '.md')):
                    continue
                result = (target.parent / 'release' / member.filename).resolve()
                if not result.is_relative_to((target.parent / 'release').resolve()):
                    raise ValueError('Unsafe font ZIP member')
                result.parent.mkdir(parents=True, exist_ok=True)
                result.write_bytes(archive.read(member))
    print(name, 'verified', flush=True)
    (DEST / '来源与校验.json').write_text(json.dumps({'retrieved_date': '2026-12-05', 'status': 'in_progress', 'files': rows}, ensure_ascii=False, indent=2), encoding='utf-8')
for repo, names in (('LxgwMarkerGothic', ('OFL.txt', 'README.md')), ('LxgwNeoXiHei', ('LICENSE.md', 'LICENSE_CHS.md', 'README.md'))):
    for name in names:
        url = f'https://api.github.com/repos/lxgw/{repo}/contents/{name}?ref=main'
        request = urllib.request.Request(url, headers={'User-Agent': 'Codex-font-source-audit'})
        with urllib.request.urlopen(request, timeout=25) as response:
            item = json.load(response)
        payload = base64.b64decode(item['content'])
        git_blob = hashlib.sha1(f'blob {len(payload)}\x00'.encode() + payload).hexdigest()
        if git_blob != item['sha']:
            raise ValueError('GitHub contents blob hash mismatch')
        path = DEST / repo / name
        path.write_bytes(payload)
        rows.append({'url': url, 'path': str(path), 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest(), 'git_blob_sha1': git_blob})
(DEST / '来源与校验.json').write_text(json.dumps({'retrieved_date': '2026-12-05', 'purpose': 'Kamigami original-font comparison; no approved choice yet', 'files': rows}, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(rows, ensure_ascii=False, indent=2))
