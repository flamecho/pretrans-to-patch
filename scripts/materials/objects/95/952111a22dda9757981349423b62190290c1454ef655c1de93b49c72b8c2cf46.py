"""Create the user's separate local game copy and apply the accepted-built ZIP."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from project_common import *
import shutil
import stat
import zipfile
SOURCE = Path(_ptp_config.value('input_dbd4d53d31'))
DESTINATION = Path(_ptp_config.value('input_34be20fa41'))

def stream_hash(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def safe_destination(root, name):
    assert name and '\\' not in name and (':' not in name) and (not name.startswith('/'))
    assert all((part not in ('', '.', '..') for part in name.rstrip('/').split('/')))
    result = (root / name).resolve()
    assert result.is_relative_to(root.resolve())
    return result

def main():
    artifact = load(ANALYSIS / 'release-artifact.json')
    archive = Path(artifact['path'])
    assert artifact['verification_complete'] and stream_hash(archive) == artifact['sha256']
    assert not DESTINATION.exists(), 'Preserve any existing user copy'
    backup = ROOT / 'build/user-patched-copy-original-backup-20261207'
    assert not backup.exists(), 'Preserve prior backup'
    with zipfile.ZipFile(SOURCE) as original, zipfile.ZipFile(archive) as patch:
        infos = original.infolist()
        names = [info.filename.casefold() for info in infos]
        assert len(names) == len(set(names))
        assert all((not stat.S_ISLNK(info.external_attr >> 16) for info in infos))
        for info in infos:
            safe_destination(DESTINATION, info.filename)
        manifest = json.loads(patch.read('manifest.json').decode('utf8'))
        targets = {row['path']: row for row in manifest['supported_originals']}
        assert len(targets) == 5 and set(targets) == set(artifact['exact_runtime_payload_files'])
        game_relative = 'The_Hand_of_the_Crownbearer'
        member_names = {info.filename for info in infos}
        assert all((game_relative + '/' + name in member_names for name in targets))
        assert shutil.disk_usage(DESTINATION.parent).free > sum((info.file_size for info in infos)) + 1024 ** 3
        DESTINATION.mkdir()
        progress('按用户要求创建独立汉化副本', [f'从原版压缩包解出完整副本到：{DESTINATION}', '仅在新副本应用已验证ZIP内五个替换文件，保留原版压缩包、成品补丁和原文件备份；不启动游戏。'])
        extracted = {}
        for info in infos:
            path = safe_destination(DESTINATION, info.filename)
            if info.is_dir():
                path.mkdir(parents=True, exist_ok=True)
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            size = 0
            with original.open(info, 'r', pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None) as source, path.open('xb') as output:
                for block in iter(lambda: source.read(4 * 1024 * 1024), b''):
                    output.write(block)
                    digest.update(block)
                    size += len(block)
            assert size == info.file_size
            extracted[info.filename] = {'sha256': digest.hexdigest(), 'size': size}
        game = DESTINATION / game_relative
        backup.mkdir(parents=True)
        for name, row in targets.items():
            source = game / name
            assert stream_hash(source) == row['source_sha256'], ('Wrong source version', name)
            saved = backup / name
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, saved)
            assert stream_hash(saved) == row['source_sha256']
        for row in manifest['original_dependencies']:
            assert stream_hash(game / row['path']) == row['sha256'], ('Wrong paired dependency', row['path'])
        for name, row in targets.items():
            payload = patch.read(name)
            assert len(payload) == row['size'] and sha(payload) == row['sha256']
            (game / name).write_bytes(payload)
            assert stream_hash(game / name) == row['sha256']
        documents = DESTINATION / '汉化补丁说明'
        documents.mkdir()
        for name in patch.namelist():
            if name.endswith('/') or name.startswith('The_Hand_of_the_Crownbearer_Data/'):
                continue
            path = safe_destination(documents, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as output:
                output.write(patch.read(name))
        final = {}
        for path in game.rglob('*'):
            if path.is_file():
                final[path.relative_to(DESTINATION).as_posix()] = stream_hash(path)
        assert set(final) == set(extracted)
        changed = {name for name in final if final[name] != extracted[name]['sha256']}
        assert changed == {game_relative + '/' + name for name in targets}
        executable = game / 'The_Hand_of_the_Crownbearer.exe'
        assert executable.exists() and final[executable.relative_to(DESTINATION).as_posix()] == extracted[executable.relative_to(DESTINATION).as_posix()]['sha256']
        assert stream_hash(archive) == artifact['sha256']
        result = {'copy_directory': str(DESTINATION), 'game_directory': str(game), 'executable': str(executable), 'source_archive': str(SOURCE), 'source_archive_sha256': stream_hash(SOURCE), 'patch_archive': str(archive), 'patch_archive_sha256': artifact['sha256'], 'source_file_count': len(extracted), 'modified_files': sorted(changed), 'other_files_byte_identical': len(extracted) - len(changed), 'original_executable_unchanged': True, 'original_file_backup': str(backup), 'all_patch_file_hashes_verified': True, 'all_original_dependencies_verified': True, 'runtime_tested': False}
        write(ANALYSIS / 'user-patched-copy.json', result)
        write(DESTINATION / '汉化副本核验.json', result)
        (DESTINATION / '启动说明.txt').write_text(f"{_ptp_config.value('text_data_1c2da023d0')}{backup}\n完整补丁说明、字体许可和校验清单见“汉化补丁说明”文件夹。\n", encoding='utf-8-sig')
        status = load(ANALYSIS / 'current-status.json')
        status.update(user_patched_copy=str(DESTINATION), user_patched_executable=str(executable), user_patched_copy_verified=True, runtime_tested=False)
        write(ANALYSIS / 'current-status.json', status)
        progress('独立汉化副本已打好补丁并核验', [f'副本：{DESTINATION}', f'启动程序：{executable}', f'193个原版文件全部解包，恰好5个补丁目标变化，其余{len(extracted) - len(changed)}个文件哈希与原版一致。', '五个原文件另存工作区备份，配套依赖与补丁ZIP哈希均通过；原版压缩包和成品补丁保留，未启动游戏。'])
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
