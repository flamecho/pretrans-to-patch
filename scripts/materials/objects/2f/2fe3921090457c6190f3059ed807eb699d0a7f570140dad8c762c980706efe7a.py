"""Read back this already-published repository without accessing credentials."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess
WORKSPACE = Path(__file__).resolve().parent
REPOSITORY = WORKSPACE.parent / 'open-source' / 'pretrans-to-patch'
GH = WORKSPACE / 'tools' / 'gh.exe'
REMOTE = 'flamecho/pretrans-to-patch'
EXPECTED_COMMIT = 'c8ada677b4b1d57cff0f6e3da0bc9f8c072cffa9'

def command(arguments):
    result = subprocess.run(arguments, cwd=REPOSITORY, check=True, capture_output=True)
    return result.stdout.decode('utf-8')

def api(endpoint):
    return json.loads(command([str(GH), 'api', endpoint]))

def main():
    endpoints = {'metadata': f'repos/{REMOTE}', 'commit': f'repos/{REMOTE}/commits/main'}
    with ThreadPoolExecutor(max_workers=3) as executor:
        pending = {key: executor.submit(api, endpoint) for key, endpoint in endpoints.items()}
        responses = {key: task.result() for key, task in pending.items()}
    metadata, commit = (responses[key] for key in ('metadata', 'commit'))
    assert metadata['owner']['login'] == 'flamecho'
    assert metadata['full_name'] == REMOTE
    assert metadata['visibility'] == 'public' and (not metadata['private'])
    assert metadata['default_branch'] == 'main'
    assert metadata['license']['spdx_id'] == 'MIT'
    local_commit = command(['git', 'rev-parse', 'HEAD']).strip()
    assert commit['sha'] == local_commit == EXPECTED_COMMIT
    assert not commit['parents'], 'Expected a single clean root commit.'
    tree_id = commit['commit']['tree']['sha']
    tree = api(f'repos/{REMOTE}/git/trees/{tree_id}?recursive=1')
    assert not tree['truncated'], 'Incomplete remote tree response.'
    assert tree['sha'] == commit['commit']['tree']['sha']
    local_tree = {}
    for entry in command(['git', 'ls-tree', '-rz', 'HEAD']).split('\x00'):
        if not entry:
            continue
        fields, path = entry.split('\t', 1)
        mode, kind, object_id = fields.split()
        local_tree[path] = {'mode': mode, 'type': kind, 'sha': object_id}
    remote_tree = {entry['path']: {key: entry[key] for key in ('mode', 'type', 'sha')} for entry in tree['tree'] if entry['type'] != 'tree'}
    assert local_tree == remote_tree, 'Remote file paths/modes/blob IDs differ.'
    assert all((entry['type'] == 'blob' and entry['mode'] == '100644' for entry in remote_tree.values()))
    manifest = json.loads((WORKSPACE / 'staged-public-manifest.json').read_text(encoding='utf-8'))
    assert set(manifest['files']) == set(local_tree)
    assert len(local_tree) == manifest['tracked_files'] == 135
    total_bytes = 0
    for path, expected_sha in manifest['files'].items():
        payload = (REPOSITORY / path).read_bytes()
        assert sha256(payload).hexdigest() == expected_sha, path
        total_bytes += len(payload)
    assert total_bytes == manifest['total_bytes']
    assert not command(['git', 'status', '--porcelain', '--untracked-files=all']).strip()
    output = {'verified_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'repository': metadata['html_url'], 'owner': metadata['owner']['login'], 'visibility': metadata['visibility'], 'default_branch': metadata['default_branch'], 'license': metadata['license']['spdx_id'], 'commit': commit['sha'], 'root_commit_has_no_parents': True, 'remote_tree': tree['sha'], 'remote_tree_truncated': False, 'files_verified': len(local_tree), 'bytes_verified': total_bytes, 'remote_paths_modes_and_blob_ids_match_local': True, 'local_files_match_prepublication_sha256_manifest': True, 'working_tree_clean': True, 'status': 'PASS'}
    (WORKSPACE / 'remote-publication-verification.json').write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(output, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
