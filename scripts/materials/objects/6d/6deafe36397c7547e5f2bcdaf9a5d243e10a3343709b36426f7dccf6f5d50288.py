"""Freeze accepted resources into current-file-relative PSP template projects."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
import zlib
from iso_files import ISOImage, BLOCK
from task_support import REPORT, SKILL, WORK, save, stage
FORMAT = 'PSP_ISO_FILE_COPY_ZLIB_V2'
CHUNK = 65536

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def build(key):
    baseline = json.loads((REPORT / f'{key}_基线与载荷.json').read_text('utf-8'))
    project = WORK / key / 'project'
    assert not project.exists()
    project.mkdir()
    title = 'クロノスタシア 简体中文补丁' if key == 'chronostasia' else '雅恋 あわゆきのうたげ 简体中文补丁'
    manifest = {'format': FORMAT, 'version': '2026.12.07-r1', 'disc_id': baseline['disc_id'], 'game': title, 'identity_rule': 'All normalized internal-file paths, source sizes and full SHA256; ISO layout is resolved on every application', 'runtime_tested': False, 'files': [], 'segments': [], 'native_resource_baseline': {'old_zip_sha256': baseline['old_zip_sha256'], 'old_exe_sha256': baseline['old_exe_sha256']}}
    total_literal, total_target = (0, 0)
    with ISOImage(baseline['source']) as original, zipfile.ZipFile(project / 'payload.zip', 'x', compression=zipfile.ZIP_STORED) as archive:
        for before, after in zip(baseline['original_files'], baseline['target_files']):
            assert before['path'] == after['path']
            path = before['path']
            assert original.files[path]['size'] == before['size'] and original.digest(path) == before['sha256']
            row = {'path': path, 'source_size': before['size'], 'target_size': after['size'], 'source_sha256': before['sha256'], 'target_sha256': after['sha256']}
            total_target += after['size']
            if before['sha256'] != after['sha256']:
                replacement = Path(baseline['replacements']) / path.lstrip('/')
                assert replacement.stat().st_size == after['size'] and sha(replacement) == after['sha256']
                stage(f'{key}正在为{path}生成文件内差分；游戏资源与旧EXE逐字节冻结。')
                index = {}
                for offset in range(0, before['size'], CHUNK):
                    value = original.read(path, offset, min(CHUNK, before['size'] - offset))
                    index.setdefault((len(value), hashlib.blake2s(value, digest_size=16).digest()), offset)
                operations, literals, pending = ([], bytearray(), None)

                def flush_copy():
                    nonlocal pending
                    if pending is not None:
                        operations.append({'kind': 'copy', 'offset': pending[0], 'size': pending[1]})
                        pending = None

                def flush_data():
                    nonlocal total_literal
                    if literals:
                        value = bytes(literals)
                        data = zlib.compress(value, 9)
                        name = f"data/{len(manifest['segments']):06d}.zlib"
                        archive.writestr(name, data)
                        entry = {'kind': 'data', 'size': len(value), 'payload': name, 'sha256': hashlib.sha256(value).hexdigest(), 'compressed_sha256': hashlib.sha256(data).hexdigest()}
                        operations.append(entry)
                        manifest['segments'].append({'file': path, **entry})
                        total_literal += len(value)
                        literals.clear()
                with replacement.open('rb') as target:
                    logical = 0
                    while (value := target.read(CHUNK)):
                        match = None
                        if logical + len(value) <= before['size'] and original.read(path, logical, len(value)) == value:
                            match = logical
                        else:
                            candidate = index.get((len(value), hashlib.blake2s(value, digest_size=16).digest()))
                            if candidate is not None and original.read(path, candidate, len(value)) == value:
                                match = candidate
                        if match is None:
                            flush_copy()
                            if len(literals) + len(value) > BLOCK:
                                flush_data()
                            literals.extend(value)
                        else:
                            flush_data()
                            if pending is not None and pending[0] + pending[1] == match:
                                pending = (pending[0], pending[1] + len(value))
                            else:
                                flush_copy()
                                pending = (match, len(value))
                        logical += len(value)
                flush_copy()
                flush_data()
                row['operations'] = operations
            manifest['files'].append(row)
        assert total_literal < total_target * 0.35
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8'))
    assert (project / 'payload.zip').stat().st_size < 256 << 20
    config = {'title': title, 'disc_id': baseline['disc_id'], 'tool_version': '2026.12.07-r1', 'payload_sha256': sha(project / 'payload.zip')}
    save(project / 'patcher_config.json', config)
    save(project / 'manifest.json', manifest)
    template = SKILL / 'assets/psp-iso-patcher-template'
    original_ui = (template / 'patcher.py').read_text('utf-8-sig')
    tail = original_ui[original_ui.index('def main():'):]
    head = f'"""Accepted PSP tool template UI with explicitly validated growth extension."""\nfrom pathlib import Path\nimport argparse\nimport json\nimport queue\nimport sys\nimport threading\nfrom patch_engine import CONFIG, TITLE, DISC_ID, read_payload, inspect_source, transform\nFORMAT = "{FORMAT}"\n\n'
    (project / 'patcher.py').write_text(head + tail, 'utf-8')
    for name in ('iso_files.py', 'patch_engine.py'):
        shutil.copyfile(WORK / name, project / name)
    builder = (template / 'build_windows.py').read_text('utf-8-sig').replace('PSP_ISO_FILE_XOR_ZLIB_V1', FORMAT)
    (project / 'build_windows.py').write_text(builder, 'utf-8')
    result = {'project': str(project), 'files': len(manifest['files']), 'changed_files': sum(('operations' in r for r in manifest['files'])), 'literal_bytes': total_literal, 'payload_bytes': (project / 'payload.zip').stat().st_size, 'resource_target_hashes_identical_to_accepted_exe': True, 'template_ui_suffix_byte_identical': (project / 'patcher.py').read_text('utf-8').endswith(tail), 'template_sources': {name: sha(template / name) for name in ('patcher.py', 'iso_files.py', 'build_payload.py', 'build_windows.py')}, 'extension': 'Explicit COPY/ZLIB per-file recipes; changed-size files append after actual source end; all namespace directory records redirected; original template size guard untouched', 'runtime_tested': False}
    save(project / 'build_provenance.json', result)
    save(REPORT / f'{key}_模板项目生成.json', result)
    stage(f"{key}文件内差分与模板项目已生成，{result['payload_bytes']}字节；原文字/字库/换行目标SHA保持。")
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    for selected in sys.argv[1:] or ('chronostasia', 'miyako'):
        build(selected)
