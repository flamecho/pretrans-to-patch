from __future__ import annotations
import hashlib
import json
import sys
import zipfile
from pathlib import Path, PurePosixPath

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def verify(path: Path) -> dict:
    with zipfile.ZipFile(path, 'r') as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise ValueError('The patch ZIP contains duplicate member names')
        for name in names:
            member = PurePosixPath(name)
            if name.startswith('/') or '\\' in name or '..' in member.parts or (':' in member.parts[0]):
                raise ValueError(f'Unsafe ZIP path: {name}')
        bad_member = archive.testzip()
        if bad_member:
            raise ValueError(f'The ZIP CRC check failed for {bad_member}')
        manifest = json.loads(archive.read('manifest.json').decode('utf-8'))
        checksums = archive.read('SHA256SUMS.txt').decode('utf-8').splitlines()
        sums = {}
        for line in checksums:
            if not line.strip():
                continue
            digest, name = line.split('  ', 1)
            sums[name] = digest.lower()
        actual_files = set(names) - {'SHA256SUMS.txt', 'manifest.json'}
        manifest_files = manifest.get('files', {})
        if set(manifest_files) != actual_files:
            raise ValueError('manifest.json does not cover exactly the package payload files')
        expected_sums = actual_files | {'manifest.json'}
        if set(sums) != expected_sums:
            raise ValueError('SHA256SUMS.txt does not cover exactly the package files')
        for name in sorted(expected_sums):
            digest = sha256(archive.read(name))
            expected = sums[name]
            if digest != expected:
                raise ValueError(f'SHA-256 mismatch for {name}: expected {expected}, found {digest}')
            if name in manifest_files and digest != manifest_files[name].lower():
                raise ValueError(f'manifest.json SHA-256 mismatch for {name}')
        if manifest.get('runtime_tested') is not False:
            raise ValueError('The release must report runtime_tested: false')
        if manifest.get('target_platform') != 'native Windows PC':
            raise ValueError('The release target is not the requested native PC platform')
        if manifest.get('install_mode') != 'one_click_self_patch_and_launch':
            raise ValueError('The release must use the one-click self-patching launch mode')
        if manifest['artifact'].get('filename') != manifest['source']['exe'].get('filename'):
            raise ValueError('The overlay artifact must replace the matching source executable')
        launcher_path = manifest['payloads'].get('launcher', {}).get('path')
        if launcher_path != 'Natalia_简体中文启动.cmd':
            raise ValueError('The package must expose the expected click-to-launch command file')
        if any((name.lower().endswith(('.ps1', '.bat', '.msi')) for name in names)):
            raise ValueError('The no-installer release must not contain extra installer scripts or packages')
        if any((name.lower().endswith('.cmd') and name != launcher_path for name in names)):
            raise ValueError('The package contains an unexpected command script')
        delta_path = manifest['artifact']['delta']['path']
        payload_paths = {entry['path'] for entry in manifest['payloads'].values()}
        if not payload_paths.issubset(set(names)):
            raise ValueError('A declared overlay/tool payload is missing from the package')
        delta_size = archive.getinfo(delta_path).file_size
        source_size = manifest['source']['exe']['bytes']
        if delta_size >= source_size:
            raise ValueError('The release delta is not smaller than the original executable')
        if 'MyGame.exe' in names or manifest['artifact']['filename'] in names:
            raise ValueError('The patch ZIP must not contain a complete game executable')
        if any((name.lower().endswith('.rar') for name in names)):
            raise ValueError('The patch ZIP must not contain the original game archive')
        executable_members = [info for info in infos if info.filename.lower().endswith('.exe')]
        if any((info.filename != manifest['payloads']['xdelta']['path'] for info in executable_members)):
            raise ValueError('The patch contains an unexpected executable payload')
        if sum((info.file_size for info in infos)) >= 50000000:
            raise ValueError('The patch package exceeds the allowed non-game payload budget')
        return {'zip': str(path), 'zip_bytes': path.stat().st_size, 'members': len(infos), 'expanded_bytes': sum((info.file_size for info in infos)), 'delta_path': delta_path, 'delta_bytes': delta_size, 'source_exe_bytes': source_size, 'complete_game_payloads': 0, 'runtime_tested': False}

def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit('usage: verify_natalia_patch.py <patch.zip>')
    print(json.dumps(verify(Path(sys.argv[1])), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
