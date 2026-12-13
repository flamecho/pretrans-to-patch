"""Read back the public documentation update and its published ZIP."""
import _ptp_source_config_6701329056 as _ptp_config
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile
PRIVATE = Path(__file__).resolve().parent
REPOSITORY = PRIVATE.parent / 'open-source' / 'pretrans-to-patch'
GH = PRIVATE / 'tools' / 'gh.exe'
REMOTE = 'flamecho/pretrans-to-patch'
VERSION = '1.0.1'
TAG = 'v' + VERSION

def command(arguments):
    result = subprocess.run(arguments, cwd=REPOSITORY, capture_output=True, check=True)
    return result.stdout.decode('utf-8')

def api(endpoint):
    return json.loads(command([str(GH), 'api', endpoint]))

def main():
    manifest = json.loads((PRIVATE / 'public-manifest-1.0.1.json').read_text(encoding='utf-8'))
    endpoints = {'repository': f'repos/{REMOTE}', 'main': f'repos/{REMOTE}/commits/main', 'tag': f'repos/{REMOTE}/commits/{TAG}', 'readme': f'repos/{REMOTE}/contents/README.md?ref={TAG}', 'release': f'repos/{REMOTE}/releases/tags/{TAG}'}
    with ThreadPoolExecutor(max_workers=5) as executor:
        pending = {key: executor.submit(api, endpoint) for key, endpoint in endpoints.items()}
        responses = {key: task.result() for key, task in pending.items()}
    assert responses['repository']['visibility'] == 'public'
    assert responses['repository']['default_branch'] == 'main'
    assert responses['main']['sha'] == responses['tag']['sha'] == manifest['commit']
    readme = b64decode(responses['readme']['content'])
    assert readme == (REPOSITORY / 'README.md').read_bytes()
    assert '**版本：1.0.1**' in readme.decode('utf-8')
    tree_id = responses['tag']['commit']['tree']['sha']
    tree = api(f'repos/{REMOTE}/git/trees/{tree_id}?recursive=1')
    assert tree['sha'] == tree_id and (not tree['truncated'])
    remote_files = {item['path']: (item['mode'], item['type'], item['sha']) for item in tree['tree'] if item['type'] != 'tree'}
    local_files = {}
    for entry in command(['git', 'ls-tree', '-rz', 'HEAD']).split('\x00'):
        if entry:
            metadata, path = entry.split('\t', 1)
            local_files[path] = tuple(metadata.split())
    assert remote_files == local_files
    assert set(remote_files) == set(manifest['files'])
    release = responses['release']
    assert release['tag_name'] == TAG
    assert not release['draft'] and (not release['prerelease'])
    name = 'pretrans-to-patch-1.0.1.zip'
    assert len(release['assets']) == 1
    asset = release['assets'][0]
    assert asset['name'] == name
    assert asset['size'] == manifest['archive_bytes']
    if asset.get('digest'):
        assert asset['digest'] == 'sha256:' + manifest['archive_sha256']
    readback = PRIVATE / 'release-readback-1.0.1'
    readback.mkdir(exist_ok=False)
    command([str(GH), 'release', 'download', TAG, '--repo', REMOTE, '--pattern', name, '--dir', str(readback)])
    downloaded = readback / name
    assert sha256(downloaded.read_bytes()).hexdigest() == manifest['archive_sha256']
    with ZipFile(downloaded) as archive:
        assert archive.testzip() is None
        expected = {'pretrans-to-patch/' + name: digest for name, digest in manifest['files'].items()}
        members = [entry for entry in archive.infolist() if not entry.is_dir()]
        assert len(members) == len(expected) == len({entry.filename for entry in members})
        assert {entry.filename for entry in members} == set(expected)
        for member, digest in expected.items():
            assert sha256(archive.read(member)).hexdigest() == digest, member
    assert not command(['git', 'status', '--porcelain', '--untracked-files=all']).strip()
    report = {'verified_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'version': VERSION, 'commit': manifest['commit'], 'repository': responses['repository']['html_url'], 'release': release['html_url'], 'asset_url': asset['browser_download_url'], 'archive': manifest['archive'], 'archive_bytes': manifest['archive_bytes'], 'archive_sha256': manifest['archive_sha256'], 'remote_files_verified': len(remote_files), 'remote_readme_matches': True, 'remote_branch_and_tag_match': True, 'downloaded_release_zip_matches': True, 'zip_crc_and_all_member_hashes': 'PASS', 'working_tree_clean': True, 'status': 'PASS'}
    (PRIVATE / 'release-1.0.1-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    entry = f"\n\n## {report['verified_at']}{_ptp_config.value('text_data_add263b515')}{report['commit']}；main和v1.0.1已推送，发布页 {report['release']}。\n- ZIP：{report['archive']}，{report['archive_bytes']}字节；SHA256：{report['archive_sha256']}{_ptp_config.value('text_data_914a610603')}"
    for log in [PRIVATE / 'progress.md', Path(_ptp_config.value('input_2c3808579c'))]:
        with log.open('a', encoding='utf-8', newline='\n') as stream:
            stream.write(entry)
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
