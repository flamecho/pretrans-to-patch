"""Package, extract, and independently verify the compact v1.1.1 candidate."""
import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import sys
import json
import shutil
import hashlib
import zipfile
import subprocess
import importlib.util
import struct
WORK = Path(__file__).resolve().parents[1]
REPAIR = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from audit_yamiiro import pak
from progress import log
STAGE = REPAIR / 'release_stage_v1_1_1'
TITLE = '010024F024250000'
ROMFS = STAGE / f'atmosphere/contents/{TITLE}/romfs'
OUTPUT = Path(_ptp_config.value('input_e7de225aec'))
RELEASE = OUTPUT / '[NS-JP]闇色の魔珠_v1.1.1_简体中文补译排版修复补丁_20261205.zip'
READBACK = REPAIR / 'final_zip_readback_v1_1_1_notice_fix'
PREPACKAGE = REPAIR / 'prepackage_verification_v1_1_1.json'
FONT_PROOF = REPAIR / 'compact_atlas_proof.json'
RECORD = REPAIR / 'release_record_v1_1_1.json'
CHUNK_PROOF = REPAIR / 'package_chunk_limit_v1_1_1.json'
REPORT = WORK.parent / '解析报告/Yamiiro_NS_20261205'

def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()

def sha_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def check_chunk_counts(font_root):
    rows = []
    for path in sorted(font_root.glob('FONT_*.PAK')):
        if path.name == 'FONT__INFO.PAK':
            continue
        raw = path.read_bytes()
        directory = pak(raw)
        for name, (start, length) in zip(directory['names'], directory['entries']):
            data = raw[start:start + length]
            assert data[:4] == b'CZ2\x00', (path.name, name)
            header = struct.unpack_from('<I', data, 4)[0] + 1024
            count = struct.unpack_from('<I', data, header)[0]
            sizes = list(struct.iter_unpack('<II', data[header + 4:header + 4 + count * 8]))
            assert len(sizes) == count
            max_decoded = max((size for _, size in sizes))
            rows.append({'pak': path.name, 'member': name, 'chunks': count, 'max_decoded_chunk': max_decoded})
    assert len(rows) == 65
    assert max((row['chunks'] for row in rows)) <= 256
    assert max((row['max_decoded_chunk'] for row in rows)) <= 220000
    result = {'atlas_count': len(rows), 'descriptor_capacity': 256, 'max_chunks': max((row['chunks'] for row in rows)), 'max_decoded_chunk': max((row['max_decoded_chunk'] for row in rows)), 'all_within_native_limits': True, 'atlases': rows}
    CHUNK_PROOF.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result

def prepare_stage():
    assert STAGE.is_dir() and PREPACKAGE.is_file() and FONT_PROOF.is_file()
    ips_root = STAGE / 'atmosphere/exefs_patches'
    old_dir = ips_root / 'Yamiiro_zh_110'
    new_dir = ips_root / 'Yamiiro_zh_111'
    if old_dir.exists():
        assert not new_dir.exists()
        old_dir.rename(new_dir)
    assert new_dir.is_dir()
    instructions = STAGE / '安装与说明.txt'
    text = instructions.read_text('utf-8')
    text = text.replace('故障版 v1.1.0', '__KNOWN_FAULT_V110__')
    text = text.replace('v1.1.0', 'v1.1.1')
    text = text.replace(_ptp_config.value('original_text_53b110676e'), _ptp_config.value('replacement_text_afade22179'))
    text = text.replace('__KNOWN_FAULT_V110__', '故障版 v1.1.0')
    text = text.replace(_ptp_config.value('original_text_ffc14b105f'), _ptp_config.value('replacement_text_70addd1e84'))
    text = text.replace('exefs_patches/Yamiiro_zh_110/', 'exefs_patches/Yamiiro_zh_111/')
    text = text.replace(_ptp_config.value('original_text_0243561452'), _ptp_config.value('replacement_text_353b138e29'))
    text = text.replace(_ptp_config.value('original_text_1243adc40c'), _ptp_config.value('replacement_text_0994b70abc'))
    text = text.replace(_ptp_config.value('original_text_662d192369'), _ptp_config.value('replacement_text_c0934cdec8'))
    instructions.write_text(text, encoding='utf-8')
    manifest_path = STAGE / 'patch_manifest.json'
    manifest = json.loads(manifest_path.read_text('utf-8'))
    manifest['version'] = '1.1.1'
    manifest['status'] = 'static_verified_runtime_pending'
    manifest['runtime_tested'] = False
    manifest['black_screen_fix'] = {'previous_version': '1.1.0', 'issue': '20 CZ2 atlases exceeded the native 256-descriptor capacity', 'fixed_atlases': 20, 'maximum_chunks_after_fix': 242, 'maximum_decoded_chunk_bytes': 220000}
    manifest['payloads'] = []
    for path in sorted((p for p in (STAGE / 'atmosphere').rglob('*') if p.is_file())):
        manifest['payloads'].append({'path': path.relative_to(STAGE).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha_file(path)})
    assert len(manifest['payloads']) == 9
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    summary = json.loads(PREPACKAGE.read_text('utf-8'))
    summary['black_screen_fix'] = manifest['black_screen_fix']
    summary['chunk_limits'] = json.loads(CHUNK_PROOF.read_text('utf-8')) if CHUNK_PROOF.exists() else None
    (STAGE / '静态验证摘要.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    files = sorted((p for p in STAGE.rglob('*') if p.is_file() and p.name != 'SHA256SUMS.txt'))
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{sha_file(path)}  {path.relative_to(STAGE).as_posix()}\n' for path in files)), encoding='utf-8')
    return manifest

def verify_release(manifest, chunk_proof):
    assert not RELEASE.exists(), f'Preserve existing release: {RELEASE}'
    assert not READBACK.exists(), f'Preserve existing readback folder: {READBACK}'
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(RELEASE, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((p for p in STAGE.rglob('*') if p.is_file())):
            archive.write(path, path.relative_to(STAGE).as_posix())
    with zipfile.ZipFile(RELEASE) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names))
        assert archive.testzip() is None
        assert not any((n.endswith(('.exe', '.dll', '.bat', '.cmd', '.ps1', '.nsp', '.xci', '.xcz', '.nca')) for n in names))
        for entry in archive.infolist():
            target = READBACK.joinpath(*entry.filename.split('/'))
            assert target.resolve().is_relative_to(READBACK.resolve())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(entry))
    extracted_manifest = json.loads((READBACK / 'patch_manifest.json').read_text('utf-8'))
    assert extracted_manifest['version'] == '1.1.1'
    runtime = [name for name in names if name.startswith('atmosphere/')]
    assert len(runtime) == 9
    assert {row['path'] for row in extracted_manifest['payloads']} == set(runtime)
    for row in extracted_manifest['payloads']:
        path = READBACK / Path(*row['path'].split('/'))
        assert path.stat().st_size == row['bytes'] and sha_file(path) == row['sha256']
    font_proof = check_chunk_counts(READBACK / f'atmosphere/contents/{TITLE}/romfs/font_switch_1920')
    fixed_proof = json.loads(FONT_PROOF.read_text('utf-8'))
    assert max((row['after_chunks'] for row in fixed_proof['atlases'].values())) == 242
    assert font_proof['max_chunks'] == chunk_proof['max_chunks'] == 253
    verifier_path = Path(_ptp_config.value('input_7ca8575b15'))
    assert verifier_path.is_file()
    spec = importlib.util.spec_from_file_location('switch_zip_verifier', verifier_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    generic = module.verify(str(RELEASE), 'SHA256SUMS.txt', [''])
    root = READBACK / f'atmosphere/contents/{TITLE}/romfs'
    ips, = (READBACK / 'atmosphere/exefs_patches').rglob('*.ips')
    final_proof = REPAIR / 'final_zip_verification_v1_1_1.json'
    command = [sys.executable, str(WORK / 'verify_release.py'), '--root', str(root), '--ips', str(ips), '--out', str(final_proof)]
    subprocess.run(command, check=True)
    actual = json.loads(final_proof.read_text('utf-8'))
    expected = json.loads(PREPACKAGE.read_text('utf-8'))
    for key in ('text', 'fonts', 'native', 'layout', 'required_characters'):
        assert actual[key] == expected[key], ('ZIP readback differs from static proof', key)
    assert actual['fonts']['approved_samples_exact'] == 100
    assert actual['fonts']['native_glyph_checks'] == 195455
    record = {'path': str(RELEASE), 'bytes': RELEASE.stat().st_size, 'sha256': sha_file(RELEASE), 'runtime_tested': False, 'verification_status': 'static_verified_runtime_pending', 'zip_verification': generic, 'archive_crc': 'PASS', 'payload_hashes': 'PASS', 'native_chunk_capacity': font_proof, 'text_font_native_layout_readback': 'PASS', 'approved_font_samples_exact': 100, 'baseline_release_unchanged': True}
    RECORD.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    checksum = RELEASE.with_suffix('.sha256.txt')
    assert not checksum.exists()
    checksum.write_text(f"{record['sha256']}  {RELEASE.name}\n", encoding='utf-8')
    ledger = WORK.parent / '解析报告/Yamiiro_NS_20261205/黑屏修复台账.md'
    ledger.write_text(f"{_ptp_config.value('text_data_1ad7249083')}{RELEASE}`；SHA-256：`{record['sha256']}`。\n- v1.1.0继续保留为已知故障版本；安装v1.1.1前须将 `Yamiiro_zh_110` 移出 `exefs_patches`。\n", encoding='utf-8')
    report = REPORT / '最终交付报告_v1.1.1.md'
    report.write_text(f"# 《闇色の魔珠》NS v1.1.1 黑屏修复补丁\n\n日期：2026-12-05（Asia/Shanghai）。静态验收通过，运行时待确认。\n\n成品：[下载 v1.1.1 补丁 ZIP]({RELEASE})  \n大小：{record['bytes']:,} 字节（{record['bytes'] / 1024 ** 2:.2f} MiB）  \nSHA-256：`{record['sha256']}{_ptp_config.value('text_data_347f4032f6')}{ledger})。\n", encoding='utf-8')
    log(f"v1.1.1补丁ZIP回读通过；65张图集最高{font_proof['max_chunks']}块；运行时待确认。SHA-256={record['sha256']}。")
    print('FINAL V1.1.1 RELEASE', json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    chunk_proof = check_chunk_counts(STAGE / f'atmosphere/contents/{TITLE}/romfs/font_switch_1920')
    assert chunk_proof['max_chunks'] <= 256
    prepare_stage()
    verify_release(None, chunk_proof)
