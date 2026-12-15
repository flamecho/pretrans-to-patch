"""Verify cached font files against their primary publisher repositories online."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from datetime import datetime
import base64
import hashlib
import json
from pathlib import Path
import urllib.request
WORK = Path(__file__).resolve().parent
FONTS = WORK.parent / 'resources/fonts'
OUTPUT = FONTS / 'BeastsPrincesses_candidates_20261205'

def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'VN-font-source-audit/1.0'})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()

def git_blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()

def repo_file(repository, relative, ref=None):
    url = f'https://api.github.com/repos/{repository}/contents/{relative}'
    if ref:
        url += '?ref=' + ref
    metadata = json.loads(fetch(url))
    assert metadata['encoding'] == 'base64'
    data = base64.b64decode(metadata['content'])
    assert git_blob(data) == metadata['sha'] and len(data) == metadata['size']
    return (data, url)

def main():
    OUTPUT.mkdir(exist_ok=True)
    report = {'checked_at': datetime.now().astimezone().isoformat(timespec='seconds'), 'fonts': []}
    for repo, branch, relative, local in (('adobe-fonts/source-han-serif', 'release', 'OTF/SimplifiedChinese/SourceHanSerifSC-Regular.otf', FONTS / 'source-han-serif/SourceHanSerifSC-Regular.otf'), ('adobe-fonts/source-han-sans', '6c709ca72d3d7c46ab42ebecc1a26e7d69595a37', 'OTF/SimplifiedChinese/SourceHanSansSC-Medium.otf', FONTS / 'source-han-sans/SourceHanSansSC-Medium.otf')):
        metadata_url = f'https://api.github.com/repos/{repo}/contents/{relative}?ref={branch}'
        meta = json.loads(fetch(metadata_url))
        data = local.read_bytes()
        assert git_blob(data) == meta['sha'] and len(data) == meta['size'], local
        entry = {'file': str(local), 'repository': 'https://github.com/' + repo, 'ref': branch, 'metadata_url': metadata_url, 'source_url': meta['download_url'], 'git_blob': meta['sha'], 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data), 'license': 'SIL Open Font License 1.1', 'reuse_verified_cache': True}
        for leaf in ('LICENSE.txt', 'README.md'):
            payload, url = repo_file(repo, leaf, branch)
            path = OUTPUT / (repo.split('/')[-1] + '_' + leaf)
            path.write_bytes(payload)
            entry.setdefault('provenance_files', []).append({'path': str(path), 'url': url, 'sha256': hashlib.sha256(payload).hexdigest()})
        report['fonts'].append(entry)
        print('Official Git blob verified', local.name, flush=True)
    repository = 'Warren2060/ChillRound'
    release_url = f'https://api.github.com/repos/{repository}/releases/tags/v3.200'
    release = json.loads(fetch(release_url))
    asset, = [a for a in release['assets'] if a['name'] == 'ChillRoundF_v3.200.zip']
    archive = FONTS / 'TYB_MAIN_ChillRound_official_20261204/ChillRoundF_v3.200.zip'
    data = archive.read_bytes()
    assert len(data) == asset['size']
    assert hashlib.sha256(data).hexdigest() == '7a061e39cc8f377ce122f0ae68d1fe3ef43d78431388362c61ea8d695722d267'
    if asset.get('digest'):
        assert asset['digest'] == 'sha256:' + hashlib.sha256(data).hexdigest()
    import zipfile
    with zipfile.ZipFile(archive) as z:
        payload = z.read('ChillRoundF_v3.200/ChillRoundFRegular.otf')
        face = FONTS / 'chill-round-v3.200/ChillRoundFRegular.otf'
        assert face.read_bytes() == payload
        license_data = z.read('ChillRoundF_v3.200/LICENSE.txt')
        license_path = OUTPUT / 'ChillRound_LICENSE.txt'
        license_path.write_bytes(license_data)
    readme_data, readme_url = repo_file(repository, 'README.md')
    (OUTPUT / 'ChillRound_README.md').write_bytes(readme_data)
    report['fonts'].append({'file': str(face), 'repository': 'https://github.com/' + repository, 'release_url': release_url, 'source_url': asset['browser_download_url'], 'version': 'v3.200', 'archive_sha256': hashlib.sha256(data).hexdigest(), 'sha256': hashlib.sha256(payload).hexdigest(), 'license': 'SIL Open Font License 1.1', 'license_path': str(license_path), 'reuse_verified_cache': True, 'verification': 'Official release metadata and retained official archive; font member byte equality'})
    (OUTPUT / '来源与授权.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Verified font provenance saved', OUTPUT, flush=True)
if __name__ == '__main__':
    main()
