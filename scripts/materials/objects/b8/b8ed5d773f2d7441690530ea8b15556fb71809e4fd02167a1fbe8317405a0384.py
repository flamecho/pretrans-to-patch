"""Download and verify the official half-rounded face and its matching license."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import urllib.request
import hashlib
import json
import base64
WORK = Path(__file__).resolve().parent
OUT = WORK.parent / 'resources/fonts/Yamiiro_NS_candidates_20261205'
OUT.mkdir(exist_ok=True)
FILES = {'ChillRoundM.ttf': ('512df54ae58ee94f37169a9a5871d91ebe536241', 6853208), 'LICENSE': ('2085722df0e89c86cc29257414ac9377e1747d17', 4375), 'README.md': ('ed1843c7130a34f531022dbcb8856e736b9a86ca', 3582)}

def read_blob(sha):
    url = f'https://api.github.com/repos/Warren2060/ChillRound/git/blobs/{sha}'
    request = urllib.request.Request(url, headers={'User-Agent': 'VN-local-font-research', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read(12000000)
        assert len(body) < 12000000
    value = json.loads(body)
    assert value['sha'] == sha and value['encoding'] == 'base64'
    return (url, base64.b64decode(value['content']))
if __name__ == '__main__':
    ledger = []
    for name, (sha, length) in FILES.items():
        path = OUT / name
        if path.exists():
            payload = path.read_bytes()
            url = f'https://api.github.com/repos/Warren2060/ChillRound/git/blobs/{sha}'
        else:
            url, payload = read_blob(sha)
        assert len(payload) == length
        computed = hashlib.sha1(b'blob ' + str(len(payload)).encode('ascii') + b'\x00' + payload).hexdigest()
        assert computed == sha, (name, computed, sha)
        if not path.exists():
            path.write_bytes(payload)
        ledger.append({'file': str(path), 'url': url, 'bytes': length, 'git_blob': sha, 'sha256': hashlib.sha256(payload).hexdigest()})
        print('VERIFIED', name, length, flush=True)
    result = {'repository': 'https://github.com/Warren2060/ChillRound', 'tree_revision': '46dda1602729b58de96e3fdee9f918d7aaa64727', 'checked_date': '2026-12-05', 'files': ledger}
    (OUT / '来源与校验.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
