"""Create a compact XOR delta, licenses and version-locked release metadata."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import zipfile
import zlib
from intake import SOURCE, WORK, REPORT, ISO, record
STAGE = WORK / 'build/release_inputs'
SOURCE_HASH = '4a6bbd0cbac6d144cd5fb31d4aa756c761e4cda3e1e93e204d675aac12a42800'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    STAGE.mkdir(parents=True, exist_ok=True)
    layout = json.loads((WORK / 'translation_layout.json').read_text('utf-8'))
    assert not layout['report']['over_budget_pages']
    assert not [r for r in json.loads((WORK / 'wrap_decisions.json').read_text('utf-8')) if r['reason'] == 'word_boundary_needs_phrase_review']
    native_layout = json.loads((REPORT / '原生消息与字宽核验_v1.json').read_text('utf-8'))
    assert native_layout['status'] == 'PASS'
    resources = json.loads((REPORT / '资源重建核验_v1.json').read_text('utf-8'))
    elf = (WORK / 'build/native_v1/EBOOT.edited.ELF').read_bytes()
    assert elf == (WORK / 'build/native_v1/EBOOT.readback.ELF').read_bytes()
    encrypted = (WORK / 'build/native_v1/EBOOT.BIN').read_bytes()
    original_encrypted = (WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN').read_bytes()
    assert encrypted[:128] == original_encrypted[:128]
    assert len(encrypted) == len(original_encrypted)
    assert struct.unpack_from('<I', encrypted, 208)[0] == 3642102768
    iso = ISO(SOURCE)
    eboot = iso.find('PSP_GAME/SYSDIR/EBOOT.BIN')
    assert eboot['size'] == len(encrypted)
    segments = [{'offset': eboot['lba'] * 2048, 'data': encrypted, 'kind': 'PSP_GAME/SYSDIR/EBOOT.BIN'}]
    for s in resources['segments']:
        data = (WORK / 'build/resources_v1' / s['file']).read_bytes()
        assert sha(data) == s['sha256'] and len(data) == s['size']
        segments.append({'offset': s['iso_offset'], 'data': data, 'kind': s['file']})
    segments.sort(key=lambda s: s['offset'])
    previous_end = 0
    manifest = {'format': 'SRXFD_PSP_XOR_ZLIB_V1', 'game': 'スカーレッドライダーゼクス STARDUST LOVERS', 'platform': 'PSP', 'disc_id': 'ULJM-06007', 'version': '0.1.0', 'source_size': SOURCE.stat().st_size, 'source_sha256': SOURCE_HASH, 'runtime_tested': False, 'segments': []}
    blobs = {}
    with SOURCE.open('rb') as stream:
        for i, s in enumerate(segments):
            assert s['offset'] >= previous_end
            previous_end = s['offset'] + len(s['data'])
            stream.seek(s['offset'])
            original = stream.read(len(s['data']))
            delta = bytes((a ^ b for a, b in zip(original, s['data'])))
            assert len(delta) == len(s['data'])
            name = f'segments/{i:02d}.xor.zlib'
            compressed = zlib.compress(delta, 9)
            blobs[name] = compressed
            manifest['segments'].append({'offset': s['offset'], 'size': len(delta), 'kind': s['kind'], 'payload': name, 'source_sha256': sha(original), 'target_sha256': sha(s['data']), 'xor_sha256': sha(delta), 'compressed_sha256': sha(compressed), 'compressed_size': len(compressed)})
    source_hash, target_hash = (hashlib.sha256(), hashlib.sha256())
    with SOURCE.open('rb') as stream:
        index, cursor = (0, 0)
        for original in iter(lambda: stream.read(8 << 20), b''):
            source_hash.update(original)
            block = bytearray(original)
            end = cursor + len(block)
            for s in segments:
                a, b = (max(cursor, s['offset']), min(end, s['offset'] + len(s['data'])))
                if a < b:
                    block[a - cursor:b - cursor] = s['data'][a - s['offset']:b - s['offset']]
            target_hash.update(block)
            cursor = end
    assert source_hash.hexdigest() == SOURCE_HASH
    manifest['target_sha256'] = target_hash.hexdigest()
    (STAGE / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), 'utf-8')
    payload = STAGE / 'payload.zip'
    with zipfile.ZipFile(payload, 'w', compression=zipfile.ZIP_STORED) as archive:
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8'))
        for name, data in blobs.items():
            archive.writestr(name, data)
    notices = {'字体许可_OFL.txt': (WORK.parent / 'resources/fonts/SRXFD_PSP_candidates_20261206/LICENSE.txt').read_bytes(), '译库许可_CC_BY_NC_ND_4.0.txt': (WORK / 'database/LICENSE').read_bytes(), '译库原始说明.txt': (WORK / 'database/说明.txt').read_bytes()}
    for name, data in notices.items():
        (STAGE / name).write_bytes(data)
    native_report = json.loads((REPORT / '程序内文字与原生编码核验_v1.json').read_text('utf-8'))
    release = {'version': '0.1.0', 'platform': 'PSP', 'disc_id': 'ULJM-06007', 'status': 'STATIC_VERIFIED_RUNTIME_UNTESTED', 'source_size': manifest['source_size'], 'source_sha256': SOURCE_HASH, 'patched_iso_sha256': manifest['target_sha256'], 'payload_sha256': sha(payload.read_bytes()), 'translated_script_slots': 10904, 'native_text_slots': 253, 'database_candidate_slots': 9810, 'direct_supplement_slots': 1094, 'direct_supplement_unique_sources': 701, 'font': {'family': '思源宋体 SC', 'weight': 'Medium', 'glyphs': 4505, 'atlas_pages': 91, 'approved_sample_identity': True, 'referenced_translation_missing_glyphs': 0, 'nominal_px': 16, 'source_font_sha256': '1d4dc4b757c07034e2412d6edf48f54f94ec7172d4deb3b90a3e4fc9dcb94f5d'}, 'runtime_tested': False, 'translation_provenance': 'Supplied DeepSeek-V4.1-Flash unproofread database; direct model supplements and targeted editorial review; no other translation API', 'scope_exclusions': ['Text baked into images', 'Proper game/song titles retained', 'Name-entry selectable Japanese alphabet is a character repertoire, retained'], 'static_checks': {'original_native_widths': native_layout['glyph_width_cases'], 'original_native_line_parses': native_layout['original_message_parser_cases'], 'original_native_scalar_decodes': native_report['scalar_native_decoder_cases'], 'original_native_utf8_roundtrips': native_report['native_utf8_roundtrips'], 'soft_wrap_flattened_identity': True, 'executable_encrypt_decrypt_identity': True, 'native_executable_tag': 'D91613F0/type2', 'iso_size_and_metadata_preserved': True}, 'known_limitations': ['No game, emulator or hardware was launched', 'The supplied database was not fully manually proofread sentence by sentence', 'Real rendering, controls, audio and save/load behavior require user testing']}
    (STAGE / '发布信息.json').write_text(json.dumps(release, ensure_ascii=False, indent=2), 'utf-8')
    (STAGE / '使用说明.txt').write_text(f"{_ptp_config.value('text_data_51ef174c86')}{manifest['source_size']} 字节\nSHA-256：{SOURCE_HASH}\n汉化后镜像 SHA-256：{manifest['target_sha256']}{_ptp_config.value('text_data_c04cfad0e0')}", 'utf-8-sig')
    checker = {'app_entry': 'patcher', 'required_members': ['_tkinter.pyd', 'tcl86t.dll', 'tk86t.dll'], 'embedded_payloads': {'payload.zip': {'size': payload.stat().st_size, 'sha256': sha(payload.read_bytes())}}, 'required_strings': ['STARDUST LOVERS 简体中文补丁', 'SRXFD_PSP_XOR_ZLIB_V1'], 'forbidden_strings': []}
    (WORK / 'pyinstaller_check_manifest.json').write_text(json.dumps(checker, ensure_ascii=False, indent=2), 'utf-8')
    print({'payload_bytes': payload.stat().st_size, 'source_sha256': SOURCE_HASH, 'target_sha256': manifest['target_sha256'], 'segments': len(segments)})
    record(_ptp_config.value('text_data_1c19978e55'))
if __name__ == '__main__':
    main()
