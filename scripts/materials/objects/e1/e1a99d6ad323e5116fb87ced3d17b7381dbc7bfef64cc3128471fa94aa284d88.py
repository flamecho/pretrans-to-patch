"""Repackage the accepted Kaleido release without rebuilding its runtime bytes."""
from __future__ import annotations
import _ptp_source_config_50b437fb59 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import zipfile
import lz4.block
ROOT = Path(_ptp_config.value('input_694ffdfbe1'))
DELIVERY = Path(_ptp_config.value('input_c6a9315300'))
SOURCE = DELIVERY / 'sins_of_KALEIDO_简体中文补丁_v0.3.8_2026-12-05_完整Eden版.zip'
SOURCE_SHA256 = '3928c9e2b5fb1548158f8879f6f236522ddbfaa56fc15bdab418e082a7e32e39'
FILENAME = 'sins_of_KALEIDO_简体中文补丁_v0.3.8_2026-12-05_大气层版.zip'
WORK = ROOT / 'repack_atmosphere_2026-12-05_v0.3.8'
TITLE_ID = '010090802801A000'
BUILD_ID = 'AEF1FB44A4223FBA3CC364199CE3AA67'
PATCHSET = 'sins-of-kaleido-zh-cn'
SKILL = Path(_ptp_config.value('input_b7eb7f7a00'))
PROGRESS = Path(_ptp_config.value('input_a3eaebd22e'))
SOURCE_MAIN = ROOT / 'reports/extraction_reaudit/main'
SOURCE_MAIN_SHA256 = '996d0db5520970108648dfd12177b6b10366e5f1d73388a58f6cf0c3b526e477'

def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)

def digest_file(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def now() -> str:
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')

def progress(message: str) -> None:
    with PROGRESS.open('a', encoding='utf-8') as stream:
        stream.write(f'\n- {now()}《sins of KALEIDO》大气层重打包：{message}\n')
    print(message, flush=True)

def json_bytes(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def map_runtime(source_name: str) -> str:
    if source_name.startswith('romfs/'):
        return f'atmosphere/contents/{TITLE_ID}/{source_name}'
    require(source_name == f'exefs/{BUILD_ID}.ips', f'Unexpected executable payload: {source_name}')
    return f'atmosphere/exefs_patches/{PATCHSET}/{BUILD_ID}.ips'

def verify_ips_against_original(ips: bytes) -> dict:
    """Read NSO segments and apply IPS32 with Atmosphere's 0x100 adjustment."""
    require(digest_file(SOURCE_MAIN) == SOURCE_MAIN_SHA256, 'Original NSO identity changed')
    raw = SOURCE_MAIN.read_bytes()
    require(raw[:4] == b'NSO0', 'Original main is not NSO')
    require(raw[64:96] == bytes.fromhex(BUILD_ID).ljust(32, b'\x00'), 'NSO Build ID mismatch')
    flags = struct.unpack_from('<I', raw, 12)[0]
    segments = []
    for index, offset in enumerate((16, 32, 48)):
        file_offset, memory_offset, size = struct.unpack_from('<III', raw, offset)
        compressed = bool(flags & 1 << index)
        packed_size = struct.unpack_from('<I', raw, 96 + index * 4)[0] if compressed else size
        require(file_offset >= 256 and file_offset + packed_size <= len(raw), 'Invalid NSO extent')
        data = raw[file_offset:file_offset + packed_size]
        if compressed:
            data = lz4.block.decompress(data, uncompressed_size=size)
        require(len(data) == size, 'NSO segment size mismatch')
        if flags & 8 << index:
            require(hashlib.sha256(data).digest() == raw[160 + index * 32:192 + index * 32], 'NSO segment hash mismatch')
        segments.append((memory_offset, data))
    image = bytearray(max((offset + len(data) for offset, data in segments)))
    for offset, data in segments:
        image[offset:offset + len(data)] = data
    source_image_sha = hashlib.sha256(image).hexdigest()
    require(ips[:5] == b'IPS32', 'Expected IPS32')
    cursor, previous_end, count, changed_bytes = (5, 0, 0, 0)
    while ips[cursor:cursor + 4] != b'EEOF':
        require(cursor + 6 <= len(ips), 'Truncated IPS32 header')
        offset, size = struct.unpack_from('>IH', ips, cursor)
        cursor += 6
        require(size > 0 and cursor + size <= len(ips), 'Unexpected RLE or truncated IPS32')
        mapped = offset - 256
        require(offset >= 256 and mapped >= previous_end, 'Invalid IPS32 order/header overlap')
        require(any((start <= mapped and mapped + size <= start + len(data) for start, data in segments)), 'IPS32 write outside loaded NSO segments')
        payload = ips[cursor:cursor + size]
        changed_bytes += sum((a != b for a, b in zip(image[mapped:mapped + size], payload)))
        image[mapped:mapped + size] = payload
        previous_end = mapped + size
        cursor += size
        count += 1
    require(cursor + 4 == len(ips), 'IPS32 trailing bytes')
    require(count == 1060, 'Accepted IPS32 record count changed')
    return {'source_main_sha256': SOURCE_MAIN_SHA256, 'source_build_id_verified': BUILD_ID, 'source_segment_hashes_verified': True, 'ips32_records': count, 'offset_adjustment': 256, 'ordered_nonoverlapping_writes_within_loaded_segments': True, 'changed_memory_bytes': changed_bytes, 'source_mapped_sha256': source_image_sha, 'patched_mapped_sha256': hashlib.sha256(image).hexdigest(), 'patched_mapped_sha_is_new_readback_evidence_not_a_historical_candidate_claim': True, 'runtime_tested': False}

def readme() -> str:
    return f"《sins of KALEIDO 塔巡りし因果の魔女》简体中文补丁 v0.3.8\nNintendo Switch 大气层（Atmosphère）版；重新打包日期：2026-12-05\n\n一、适用版本\n日版基础游戏，Title ID：{TITLE_ID}，CNMT ContentVersion：0。\nBuild ID：{BUILD_ID}{_ptp_config.value('text_data_91da696e94')}{TITLE_ID}/romfs/Data/...\n   /atmosphere/exefs_patches/{PATCHSET}/{BUILD_ID}{_ptp_config.value('text_data_241c3ae21a')}{PATCHSET}{_ptp_config.value('text_data_d46692d42e')}{SOURCE_SHA256}{_ptp_config.value('text_data_4aedd87a06')}"

def main() -> None:
    require(not WORK.exists(), f'Fresh work directory required: {WORK}')
    require(not (DELIVERY / FILENAME).exists(), 'Refusing to overwrite a delivered release')
    require(SOURCE.stat().st_size == 543022333 and digest_file(SOURCE) == SOURCE_SHA256, 'Accepted source ZIP identity changed')
    before_config = json.loads((ROOT / 'reports/closeout_2026-12-05/cleanup_allowlist.json').read_text(encoding='utf-8-sig'))
    protected_state = []
    for entry in before_config['protected_hashes']:
        path = Path(entry['path'])
        protected_state.append({'path': str(path), 'present': path.exists(), 'sha256': digest_file(path) if path.is_file() else None})
    WORK.mkdir()
    candidate = WORK / FILENAME
    written, runtime = ([], [])
    with zipfile.ZipFile(SOURCE) as source, zipfile.ZipFile(candidate, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        infos = source.infolist()
        names = [info.filename for info in infos]
        require(len(names) == len(set((name.casefold() for name in names))) == 112, 'Source ZIP member set changed')
        source_manifest = json.loads(source.read('patch_manifest.json').decode('utf-8-sig'))
        source_payloads = {entry['path']: entry for entry in source_manifest['payloads']}
        actual_runtime = {name for name in names if name.startswith(('romfs/', 'exefs/'))}
        require(actual_runtime == set(source_payloads) and len(actual_runtime) == 90, 'Source runtime coverage mismatch')
        native = verify_ips_against_original(source.read(f'exefs/{BUILD_ID}.ips'))
        last_progress = datetime.now()
        for info in infos:
            source_name = info.filename
            is_runtime = source_name in actual_runtime
            destination = map_runtime(source_name) if is_runtime else f'docs/source-eden-v0.3.8/{source_name}'
            hasher, size = (hashlib.sha256(), 0)
            with source.open(info) as original, output.open(destination, 'w', force_zip64=True) as target:
                while (block := original.read(1024 * 1024)):
                    target.write(block)
                    hasher.update(block)
                    size += len(block)
            entry = {'path': destination, 'size': size, 'sha256': hasher.hexdigest()}
            written.append(entry)
            if is_runtime:
                require(entry['sha256'] == source_payloads[source_name]['sha256'] and size == source_payloads[source_name]['size'], f'Source payload mismatch: {source_name}')
                runtime.append({**entry, 'source_member': source_name})
            if (datetime.now() - last_progress).total_seconds() >= 110:
                progress(f'已写入{len(written)}/112份来源文件，运行资源字节校验通过；尚未交付。')
                last_progress = datetime.now()
        root_docs = {'README_安装说明.txt': readme().replace('\n', '\r\n').encode('utf-8-sig'), 'SHA256SUMS.txt': ('\n'.join((f"{item['sha256']}  {item['path']}" for item in sorted(runtime, key=lambda value: value['path']))) + '\n').encode('utf-8')}
        for name, data in root_docs.items():
            output.writestr(name, data)
            written.append({'path': name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        manifest = {'schema_version': 1, 'game_title': source_manifest['game_title'], 'patch_version': '0.3.8', 'package_revision': 'atmosphere-repack-20261205', 'target_platform': 'Nintendo Switch / Atmosphere', 'deployment_format': 'LayeredFS + exact Build-ID ExeFS IPS32', 'title_id': TITLE_ID, 'build_id': BUILD_ID, 'supported_game': source_manifest['source'], 'source_release': {'filename': SOURCE.name, 'bytes': SOURCE.stat().st_size, 'sha256': SOURCE_SHA256, 'user_accepted': True}, 'runtime_payload_count': 90, 'romfs_payload_count': 89, 'exefs_ips32_count': 1, 'runtime_bytes_changed': False, 'runtime_payloads': runtime, 'files': written, 'native_static_readback': native, 'original_audits_and_licenses': 'docs/source-eden-v0.3.8/', 'historical_docs_are_not_current_install_instructions': True, 'install_instructions': 'README_安装说明.txt', 'deployment_layout_references': ['https://github.com/Atmosphere-NX/Atmosphere/blob/master/docs/components/modules/loader.md', 'https://github.com/Atmosphere-NX/Atmosphere/blob/master/stratosphere/loader/source/ldr_patcher.cpp', 'https://github.com/Atmosphere-NX/Atmosphere/blob/master/stratosphere/ams_mitm/source/amsmitm_fs_utils.cpp'], 'runtime_tested': False, 'new_package_user_accepted': False, 'known_limitations': ['Actual Atmosphere installation, startup and rendering are untested.', 'Only the verified Japanese base at CNMT ContentVersion 0 is supported.', 'Image text remains unchanged.', 'Source long-ellipsis exception and custom-name width limits are retained.'], 'created_at': now()}
        output.writestr('patch_manifest.json', json_bytes(manifest))
    (WORK / 'native-static-readback.json').write_bytes(json_bytes(native))
    progress('大气层候选ZIP已生成；开始最终ZIP独立回读、90项源文件对比和两层清单检查。')
    generic_results = []
    commands = [[sys.executable, '-X', 'utf8', '-B', str(SKILL / 'scripts/verify_patch_zip.py'), str(candidate), '--manifest-member', 'patch_manifest.json'], [sys.executable, '-X', 'utf8', '-B', str(SKILL / 'scripts/verify_switch_patch_zip.py'), str(candidate)]]
    for command in commands:
        completed = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', check=True)
        generic_results.append(json.loads(completed.stdout))
    with zipfile.ZipFile(SOURCE) as old, zipfile.ZipFile(candidate) as new:
        new_manifest = json.loads(new.read('patch_manifest.json').decode('utf-8'))
        actual_atmosphere = {name for name in new.namelist() if name.startswith('atmosphere/')}
        require(actual_atmosphere == {item['path'] for item in new_manifest['runtime_payloads']}, 'Atmosphere runtime path coverage mismatch')
        for item in new_manifest['runtime_payloads']:
            require(new.read(item['path']) == old.read(item['source_member']), f"Repack changed runtime bytes: {item['path']}")
        require(not any((name.startswith(('romfs/', 'exefs/')) for name in new.namelist())), 'Old Eden roots leaked into package')
        require(not any(('/contents/' in name and '/exefs/' in name for name in new.namelist())), 'IPS under a wrong deployment root')
        native_again = verify_ips_against_original(new.read(map_runtime(f'exefs/{BUILD_ID}.ips')))
        require(native_again == native, 'Final ZIP IPS readback differs')
        for name in names:
            if name not in actual_runtime:
                require(new.read(f'docs/source-eden-v0.3.8/{name}') == old.read(name), f'Inherited document changed: {name}')
    for entry in protected_state:
        path = Path(entry['path'])
        require(path.exists() == entry['present'], f'Protected path state changed during repack: {path}')
        if entry['present']:
            require(digest_file(path) == entry['sha256'], f'Protected artifact changed during repack: {path}')
    package_sha = digest_file(candidate)
    destination = DELIVERY / FILENAME
    with candidate.open('rb') as original, destination.open('xb') as target:
        shutil.copyfileobj(original, target, length=8 * 1024 * 1024)
    require(destination.stat().st_size == candidate.stat().st_size and digest_file(destination) == package_sha, 'Delivered copy differs')
    summary = {'status': 'PASS', 'time': now(), 'package': str(destination), 'bytes': destination.stat().st_size, 'sha256': package_sha, 'source_package': str(SOURCE), 'source_sha256': SOURCE_SHA256, 'source_release_unchanged': True, 'historical_install_files_present_before_repack': sum((item['present'] for item in protected_state[1:])), 'historical_install_files_absent_before_repack': sum((not item['present'] for item in protected_state[1:])), 'historical_install_current_state_unchanged': True, 'historical_install_was_not_restored_or_recreated': True, 'title_id': TITLE_ID, 'build_id': BUILD_ID, 'runtime_payloads_byte_identical': 90, 'romfs_files': 89, 'ips_files': 1, 'historical_docs_and_licenses_preserved': 22, 'generic_verifiers': generic_results, 'native_static_readback': native, 'runtime_tested': False, 'new_package_user_accepted': False, 'only_repackaging_no_text_font_or_layout_rebuild': True, 'fresh_work_directory': str(WORK)}
    (WORK / 'repack-verification.json').write_bytes(json_bytes(summary))
    report = ROOT / 'reports/atmosphere_repack_2026-12-05_v0.3.8.json'
    require(not report.exists(), 'Refusing to overwrite a prior report')
    report.write_bytes(json_bytes(summary))
    (DELIVERY / f'{FILENAME}.sha256.txt').write_text(f'{package_sha}  {FILENAME}\n', encoding='utf-8')
    (DELIVERY / f'{Path(FILENAME).stem}.说明.txt').write_text(readme() + f'\n本ZIP大小：{destination.stat().st_size} 字节\nSHA-256：{package_sha}\n', encoding='utf-8-sig')
    progress(f'大气层版已交付并回读通过：{FILENAME}；90份运行资源逐字节不变，成品SHA-256为{package_sha}。原Eden包未修改，旧安装路径在本轮开始前已不存在，未重建；实机未测试。')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
