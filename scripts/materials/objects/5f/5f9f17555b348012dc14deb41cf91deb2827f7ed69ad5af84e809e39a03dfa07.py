raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import urllib.request, json, zipfile
root = Path(__file__).parent / 'bin'
root.mkdir(exist_ok=True)
request = urllib.request.Request('https://api.github.com/repos/ProjectorRays/ProjectorRays/releases/latest', headers={'User-Agent': 'vn-text-extraction'})
with urllib.request.urlopen(request, timeout=40) as response:
    release = json.load(response)
print('Release:', release['tag_name'])
for asset in release['assets']:
    print(asset['name'], asset['browser_download_url'])
    if 'win' not in asset['name'].lower() and (not asset['name'].lower().endswith('.exe')):
        continue
    path = root / asset['name']
    if not path.exists():
        urllib.request.urlretrieve(asset['browser_download_url'], path)
    if path.suffix == '.zip':
        with zipfile.ZipFile(path) as archive:
            for member in archive.infolist():
                target = (root / member.filename).resolve()
                if not target.is_relative_to(root.resolve()):
                    raise ValueError('Unsafe archive path')
            archive.extractall(root)
(root / 'release.json').write_text(json.dumps(release, ensure_ascii=False, indent=2), encoding='utf-8')
