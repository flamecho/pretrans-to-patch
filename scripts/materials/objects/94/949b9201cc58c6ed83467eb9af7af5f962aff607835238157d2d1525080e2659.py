"""Convert the frozen v0.1.1 deltas into file-relative, content-locked inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import zipfile
from intake import WORK, REPORT, SOURCE, record
from iso_files import ISOImage, canonical
BASE = WORK.parent / 'revision_v011'
STAGE = WORK / 'build/release_inputs'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    assert not STAGE.exists()
    STAGE.mkdir(parents=True)
    core = (WORK / 'patcher_core.py').read_text('utf-8')
    gui = (WORK / 'gui_fragment.txt').read_text('utf-8')
    gui = gui.replace('root.geometry("700x350")', 'root.geometry("760x390")').replace('root.minsize(620, 350)', 'root.minsize(700, 390)')
    gui = gui.replace(_ptp_config.value('original_text_7182930a2d'), _ptp_config.value('replacement_text_60b3bf096b'))
    text = core + '\n\n' + gui + '\n\nif __name__ == "__main__":\n    sys.exit(main())\n'
    compile(text, str(WORK / 'patcher.py'), 'exec')
    (WORK / 'patcher.py').write_text(text, 'utf-8')
    baseline_zip = Path(_ptp_config.value('input_d0027091f6'))
    assert sha(baseline_zip.read_bytes()) == '2d2654fe2d74d952360bfc1de0ba50ebd759007f398cde6d71853d8ab957124d'
    target = BASE / 'build/install_test_v1/STARDUST_LOVERS_简体中文_v0.1.1.iso'
    with zipfile.ZipFile(BASE / 'build/release_inputs/payload.zip') as archive:
        old = json.loads(archive.read('manifest.json'))
        blobs = {s['payload']: archive.read(s['payload']) for s in old['segments']}
    manifest = {'format': 'SRXFD_PSP_FILE_XOR_ZLIB_V2', 'version': '0.1.2', 'disc_id': 'ULJM-06007', 'platform': 'PSP', 'game': old['game'], 'game_content_baseline': '0.1.1', 'runtime_tested': False, 'identity_rule': 'All internal file paths, byte lengths and SHA256 must match. Whole ISO hash, length, padding, timestamps and file extents are not identity conditions.', 'files': [], 'segments': []}
    with ISOImage(SOURCE) as original, ISOImage(target) as patched:
        assert set(original.files) == set(patched.files) and len(original.files) == 15
        for path in sorted(original.files):
            a, b = (original.files[path], patched.files[path])
            assert a['size'] == b['size']
            source_hash, target_hash = (original.digest(path), patched.digest(path))
            if path not in ('/PSP_GAME/SYSDIR/EBOOT.BIN', '/PSP_GAME/USRDIR/IMAGE.BIN'):
                assert source_hash == target_hash
            manifest['files'].append({'path': path, 'size': a['size'], 'source_sha256': source_hash, 'target_sha256': target_hash})
        for entry in old['segments']:
            file = '/PSP_GAME/SYSDIR/EBOOT.BIN' if entry['kind'] == 'PSP_GAME/SYSDIR/EBOOT.BIN' else '/PSP_GAME/USRDIR/IMAGE.BIN'
            assert len(original.files[file]['spans']) == 1
            relative = entry['offset'] - original.files[file]['spans'][0]['physical']
            a = original.read(file, relative, entry['size'])
            b = patched.read(file, relative, entry['size'])
            assert sha(a) == entry['source_sha256'] and sha(b) == entry['target_sha256']
            manifest['segments'].append({k: v for k, v in entry.items() if k not in ('offset', 'kind')})
            manifest['segments'][-1].update({'file': file, 'relative_offset': relative})
    (STAGE / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), 'utf-8')
    with zipfile.ZipFile(STAGE / 'payload.zip', 'x', compression=zipfile.ZIP_STORED) as archive:
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8'))
        for name, data in blobs.items():
            archive.writestr(name, data)
    old_stage = BASE / 'build/release_v0.1.1'
    for path in old_stage.iterdir():
        if path.suffix.lower() in ('.png', '.html') or '许可' in path.name or path.name == '译库原始说明.txt':
            shutil.copyfile(path, STAGE / path.name)
    (STAGE / '内部文件校验清单.json').write_text(json.dumps({'disc_id': 'ULJM-06007', 'files': manifest['files'], 'whole_iso_hash_required': False, 'whole_iso_size_required': False}, ensure_ascii=False, indent=2), 'utf-8')
    release = json.loads((old_stage / '发布信息.json').read_text('utf-8'))
    for key in ('patcher', 'source_size', 'source_sha256', 'patched_iso_sha256', 'released_at', 'evidence_reports'):
        release.pop(key, None)
    release.update({'version': '0.1.2', 'tool_revision': 'internal-file identification and actual-extent patching', 'game_content_baseline_version': '0.1.1', 'game_content_baseline_zip_sha256': sha(baseline_zip.read_bytes()), 'payload_sha256': sha((STAGE / 'payload.zip').read_bytes()), 'game_target_files_unchanged': True, 'compatibility': {'file_count': 15, 'identity': 'internal paths, lengths and SHA256', 'whole_iso_hash_required': False, 'whole_iso_size_required': False, 'uses_actual_input_file_extents': True, 'preserves_input_layout_and_unrelated_bytes': True}, 'reference_original_layout_output_sha256_informational': old['target_sha256']})
    (STAGE / '发布信息.json').write_text(json.dumps(release, ensure_ascii=False, indent=2), 'utf-8')
    readme = _ptp_config.value('text_data_2a71988c97')
    (STAGE / '使用说明.txt').write_text(readme, 'utf-8-sig')
    checker = {'app_entry': 'patcher', 'required_members': ['_tkinter.pyd', 'tcl86t.dll', 'tk86t.dll'], 'embedded_payloads': {'payload.zip': {'size': (STAGE / 'payload.zip').stat().st_size, 'sha256': sha((STAGE / 'payload.zip').read_bytes())}}, 'required_strings': ['STARDUST LOVERS 简体中文补丁', 'SRXFD_PSP_FILE_XOR_ZLIB_V2'], 'forbidden_strings': []}
    (WORK / 'pyinstaller_check_manifest.json').write_text(json.dumps(checker, ensure_ascii=False, indent=2), 'utf-8')
    (REPORT / '内部文件与差分清单.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), 'utf-8')
    record(_ptp_config.value('text_data_5d562d1410'))
    print({'files': 15, 'segments': len(manifest['segments']), 'payload_size': (STAGE / 'payload.zip').stat().st_size})
if __name__ == '__main__':
    main()
