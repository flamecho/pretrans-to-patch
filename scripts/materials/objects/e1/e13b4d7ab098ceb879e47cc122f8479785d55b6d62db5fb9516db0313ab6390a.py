"""Fetch one pinned official release and preserve license/provenance in shared fonts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from pathlib import Path
import base64
import hashlib
import json
import urllib.request
import urllib.error
from preview_serif import progress
DEST = Path(_ptp_config.value('input_e52dbcd41b'))
API = 'https://api.github.com/repos/lxgw/LxgwZhiSong'
TAG = 'v1.003'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def fetch(url, accept='application/vnd.github+json', limit=30000000):
    request = urllib.request.Request(url, headers={'User-Agent': 'VNFontPreview', 'Accept': accept})
    with urllib.request.urlopen(request, timeout=25) as response:
        data = response.read(limit + 1)
        assert len(data) <= limit
        return (data, {'request_url': url, 'final_url_without_signed_query': response.url.split('?', 1)[0], 'status': response.status, 'content_type': response.headers.get('Content-Type'), 'etag': response.headers.get('ETag')})

def write(name, raw):
    path = DEST / name
    if path.exists():
        assert path.read_bytes() == raw, path
    else:
        path.write_bytes(raw)
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}

def main():
    DEST.mkdir(parents=True, exist_ok=True)
    release, meta = fetch(API + '/releases/tags/' + TAG)
    info = json.loads(release)
    write('release_v1.003.json', release)
    asset = next((a for a in info['assets'] if a['name'] == 'LXGWZhiSongMN.ttf'))
    name = asset['name']
    path = DEST / name
    if path.exists():
        data = path.read_bytes()
        acquisition = {'cache_reuse': True}
    else:
        failures = []
        for url, accept in [(asset['browser_download_url'], 'application/octet-stream'), (API + '/releases/assets/' + str(asset['id']), 'application/octet-stream')]:
            try:
                data, acquisition = fetch(url, accept)
                assert len(data) == asset['size'] and 'sha256:' + sha(data) == asset['digest']
                break
            except (OSError, AssertionError) as error:
                failures.append({'url': url, 'error': str(error)})
        else:
            raise AssertionError(failures)
        acquisition['attempt_failures'] = failures
    assert len(data) == asset['size'] and 'sha256:' + sha(data) == asset['digest']
    assert data[:4] in (b'\x00\x01\x00\x00', b'OTTO')
    font_record = write(name, data)
    docs = []
    for name in ('README.md', 'LICENSE.md', 'LICENSE_CHT.md'):
        raw, request_meta = fetch(API + '/contents/' + name + '?ref=' + TAG)
        row = json.loads(raw)
        doc = base64.b64decode(row['content'])
        git_hash = hashlib.sha1(b'blob ' + str(len(doc)).encode() + b'\x00' + doc).hexdigest()
        assert git_hash == row['sha']
        docs.append({**write(name, doc), 'git_blob_sha1': row['sha'], 'retrieval': request_meta})
    raw, request_meta = fetch('https://api.github.com/repos/lxgw/lxgw/contents/documents/xizhi_embedding_instructions.md')
    row = json.loads(raw)
    doc = base64.b64decode(row['content'])
    assert hashlib.sha1(b'blob ' + str(len(doc)).encode() + b'\x00' + doc).hexdigest() == row['sha']
    docs.append({**write('embedding_instructions.md', doc), 'git_blob_sha1': row['sha'], 'retrieval': request_meta})
    report = {'family': '霞鹜致宋 / LXGW ZhiSong', 'variant': 'MN / Modern', 'tag': TAG, 'release_published_at': info['published_at'], 'official_repository': 'https://github.com/lxgw/LxgwZhiSong', 'release_metadata': meta, 'font': font_record, 'font_download': acquisition, 'release_asset_digest': asset['digest'], 'documents': docs, 'license': 'IPA Font License Agreement v1.0', 'use': 'Current title actual-UF ten-character preview only; no font patch produced yet.'}
    (DEST / '来源与校验.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    progress('已获取官方霞鹜致宋MN v1.003并校验发布SHA-256；字体、原授权与嵌入说明已保存到共享字体目录，开始所需字符及同字格预览核对。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
