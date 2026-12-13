"""Resolve official Adobe font sources and retain notices in shared font storage."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.error
import urllib.parse
WORK = Path(__file__).resolve().parent
SHARED = Path(_ptp_config.value('input_41dea0bfb4'))

def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'GHP-font-source-audit', 'Accept': 'application/vnd.github.object+json'})
    with urllib.request.urlopen(request, timeout=40) as r:
        return r.read()

def main():
    archive = SHARED / 'GHP-font-candidates-20261204'
    archive.mkdir(exist_ok=True)
    rows = []
    for family, filenames in (('source-han-sans', ['SourceHanSansSC-Medium.otf', 'SourceHanSansSC-Bold.otf', 'SourceHanSansSC-Heavy.otf']), ('source-han-serif', ['SourceHanSerifSC-SemiBold.otf', 'SourceHanSerifSC-Bold.otf'])):
        repo = f'https://github.com/adobe-fonts/{family}'
        api = f'https://api.github.com/repos/adobe-fonts/{family}/releases/latest'
        release = json.loads(get(api))
        tag = release['tag_name']
        commit_api = f'https://api.github.com/repos/adobe-fonts/{family}/commits/{tag}'
        commit = json.loads(get(commit_api))['sha']
        base = f'https://raw.githubusercontent.com/adobe-fonts/{family}/{commit}'
        entry = {'repository': repo, 'release_api': api, 'tag': tag, 'commit': commit, 'release_url': release['html_url'], 'files': []}
        dest = archive / family
        dest.mkdir(exist_ok=True)
        for relative in ['LICENSE.txt', 'README.md'] + ['OTF/SimplifiedChinese/' + f for f in filenames]:
            url = base + '/' + relative
            info_url = f'https://api.github.com/repos/adobe-fonts/{family}/contents/{relative}?ref={commit}'
            info = json.loads(get(info_url))
            cached = SHARED / family / Path(relative).name
            if cached.exists():
                data = cached.read_bytes()
                blob_hash = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
                assert blob_hash == info['sha'], (cached, 'cached font differs from official commit')
                method = 'existing official download verified against GitHub blob identity'
            else:
                data = get(url)
                blob_hash = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\x00' + data).hexdigest()
                assert blob_hash == info['sha']
                method = 'new official download'
            assert len(data) == info['size']
            path = dest / Path(relative).name
            if path.exists():
                assert path.read_bytes() == data, path
            else:
                path.write_bytes(data)
            entry['files'].append({'path': str(path), 'url': url, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'git_blob_sha1': blob_hash, 'official_metadata_url': info_url, 'method': method})
            print(family, path.name, len(data), flush=True)
        rows.append(entry)
    text = json.dumps(rows, ensure_ascii=False, indent=2) + '\n'
    (archive / '来源与校验.json').write_text(text, encoding='utf-8')
    (WORK / 'font_online_sources.json').write_text(text, encoding='utf-8')
if __name__ == '__main__':
    main()
