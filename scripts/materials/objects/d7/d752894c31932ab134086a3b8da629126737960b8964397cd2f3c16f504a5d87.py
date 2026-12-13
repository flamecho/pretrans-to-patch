"""Package an IPS-only test with v1.1.1 native sampler hooks removed."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import sys
import json
import hashlib
import zipfile
WORK = Path(__file__).resolve().parents[1]
REPAIR = Path(__file__).resolve().parent
OUTPUT = Path(_ptp_config.value('input_d9da399043'))
TITLE = '010024F024250000'
BUILD_ID = json.loads((WORK / 'source_identity.json').read_text('utf-8'))['build_id']
RELEASE_READBACK = REPAIR / 'final_zip_readback_v1_1_1_notice_fix'
CURRENT_IPS, = (WORK / 'native_ready').glob('*.ips')
SAMPLER = json.loads((WORK / 'native_ready/sampler_proof.json').read_text('utf-8'))
DEST = OUTPUT / '[NS-JP]闇色の魔珠_v1.1.1_黑屏定位_禁用字体采样钩子IPS_20261206.zip'
PROOF = REPAIR / 'no_sampler_diagnostic_proof.json'
sys.path[:0] = [str(WORK), str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from build_yamiiro_native_ui import apply_ips, make_ips

def sha(data):
    return hashlib.sha256(data).hexdigest()

def changed_records(before, after):
    assert len(before) == len(after)
    records = {}
    position = 0
    while position < len(before):
        if before[position] == after[position]:
            position += 1
            continue
        start = position
        while position < len(before) and before[position] != after[position]:
            position += 1
        records[start] = after[start:position]
    return records

def main():
    assert not DEST.exists(), f'Preserve existing diagnostic package: {DEST}'
    original = (WORK / 'main.flat').read_bytes()
    current = bytearray(apply_ips(original, CURRENT_IPS.read_bytes()))
    disabled_ranges = []
    for hook in SAMPLER['hooks']:
        site = hook['site']
        current[site:site + 4] = original[site:site + 4]
        disabled_ranges.append((site, site + 4))
        for pad in hook['padding']:
            current[pad:pad + 12] = original[pad:pad + 12]
            disabled_ranges.append((pad, pad + 12))
    for start, end in disabled_ranges:
        assert current[start:end] == original[start:end]
    for offset, data in zip((h['site'] for h in SAMPLER['hooks']), (original[h['site']:h['site'] + 4] for h in SAMPLER['hooks'])):
        assert current[offset:offset + 4] == data
    patched = bytes(current)
    ips = make_ips(changed_records(original, patched))
    assert apply_ips(original, ips) == patched
    assert sum((1 for start, end in disabled_ranges if original[start:end] != patched[start:end])) == 0
    full = bytearray(apply_ips(original, CURRENT_IPS.read_bytes()))
    allowed = {position for start, end in disabled_ranges for position in range(start, end)}
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(full, patched))))
    native = json.loads((WORK / 'native_ready/proof.json').read_text('utf-8'))
    for row in native['supplements']:
        value = row['translation'].encode(row.get('encoding', 'utf-8'))
        assert patched[row['offset']:row['offset'] + len(value)] == value
    ips_name = f'atmosphere/exefs_patches/Yamiiro_zh_111_noSampler/{BUILD_ID}.ips'
    readme = _ptp_config.value('text_data_e05f1ed9b4')
    manifest = {'purpose': 'diagnostic_only_disable_two_sampler_hooks', 'title_id': TITLE, 'build_id': BUILD_ID, 'requires_v1_1_1_romfs': True, 'runtime_tested': False, 'restored_hook_calls': [hook['site'] for hook in SAMPLER['hooks']], 'restored_padding_blocks': [pad for hook in SAMPLER['hooks'] for pad in hook['padding']], 'disabled_byte_ranges': [[start, end] for start, end in disabled_ranges], 'ips_bytes': len(ips), 'ips_sha256': sha(ips), 'all_other_native_bytes_match_v1_1_1': True, 'native_ui_supplements_preserved': len(native['supplements'])}
    PROOF.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    entries = {ips_name: ips, '诊断说明.txt': readme.encode('utf-8'), '诊断清单.json': json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8') + b'\n'}
    sums = ''.join((f'{sha(data)}  {name}\n' for name, data in sorted(entries.items())))
    entries['SHA256SUMS.txt'] = sums.encode('utf-8')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(DEST, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(entries.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(DEST) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert set(names) == set(entries)
        assert not any((name.lower().endswith(('.xci', '.nsp', '.nca')) for name in names))
        assert archive.read(ips_name) == ips
        assert archive.read('SHA256SUMS.txt').decode('utf-8') == sums
    record = {'path': str(DEST), 'bytes': DEST.stat().st_size, 'sha256': sha(DEST.read_bytes()), 'ips_bytes': len(ips), 'ips_sha256': sha(ips), 'runtime_tested': False, 'verification_status': 'static_diagnostic_patch_only'}
    (REPAIR / 'no_sampler_diagnostic_release.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUTPUT / (DEST.name + '.sha256.txt')).write_text(f"{record['sha256']}  {DEST.name}\n", encoding='utf-8')
    print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
