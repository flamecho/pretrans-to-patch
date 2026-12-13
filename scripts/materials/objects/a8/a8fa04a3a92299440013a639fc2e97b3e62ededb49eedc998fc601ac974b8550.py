from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
from pathlib import Path
WORK = Path(_ptp_config.value('input_f46bac6c0a'))
SCRATCH = WORK / 'scratch_pgd_validation_20261203'

def digest_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def digest_range(path: Path, offset: int, size: int) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        stream.seek(offset)
        remaining = size
        while remaining:
            chunk = stream.read(min(4 * 1024 * 1024, remaining))
            if not chunk:
                raise EOFError(f'Unexpected EOF in {path} at {offset + size - remaining}')
            h.update(chunk)
            remaining -= len(chunk)
    return h.hexdigest()

def main() -> None:
    original_pgd = WORK / 'source' / 'PSP_GAME' / 'INSDIR' / 'INSTALL.BIN'
    roundtrip_pgd = SCRATCH / 'INSTALL.BIN.roundtrip'
    original_plain = SCRATCH / 'INSTALL.BIN.decrypt'
    roundtrip_plain = SCRATCH / 'INSTALL.BIN.roundtrip.decrypt'
    log = WORK / 'audit' / 'pgdecrypt_source_validation_20261203.log'
    log_text = log.read_text(encoding='utf-8-sig', errors='replace')
    required = ('pgd_open: MAC_80 check pass.', 'pgd_decrypt: MAC_table check pass.')
    if any((log_text.count(item) < 2 for item in required)):
        raise ValueError('pgdecrypt log does not show header and MAC-table passes for both files')
    original_hash = digest_file(original_pgd)
    roundtrip_hash = digest_file(roundtrip_pgd)
    if original_hash != roundtrip_hash:
        raise ValueError('PGD re-encryption was not byte-identical')
    original_plain_hash = digest_file(original_plain)
    roundtrip_plain_hash = digest_file(roundtrip_plain)
    if original_plain_hash != roundtrip_plain_hash:
        raise ValueError('Roundtrip PGD did not decrypt to the original plaintext bytes')
    root = json.loads((WORK / 'audit' / 'root_inventory.json').read_text(encoding='utf-8'))
    checked = []
    with original_plain.open('rb') as pgd_data:
        for name, record in root.items():
            if len(record) != 3:
                continue
            _, size, offset = record
            size, offset = (int(size), int(offset))
            extracted = WORK / 'plain' / name
            if not extracted.is_file():
                continue
            if extracted.stat().st_size != size:
                raise ValueError(f'Extracted member size mismatch: {name}')
            baseline_hash = digest_file(extracted)
            full_hash = digest_range(original_plain, offset, size)
            if baseline_hash != full_hash:
                raise ValueError(f'PGD plaintext range differs from extracted baseline: {name}')
            checked.append({'member': name, 'offset': offset, 'bytes': size, 'sha256': full_hash})
    if len(checked) < 10:
        raise ValueError(f'Too few root data ranges independently matched: {len(checked)}')
    report = {'status': 'PASS', 'runtime_tested': False, 'source_install_bin_bytes': original_pgd.stat().st_size, 'source_install_bin_sha256': original_hash, 'reencrypted_install_bin_sha256': roundtrip_hash, 'pgd_ciphertext_byte_identical': True, 'pgdecrypt_mac80_and_table_checks': 'PASS for original and re-encrypted PGD', 'decrypted_data_bytes': original_plain.stat().st_size, 'source_decrypted_data_sha256': original_plain_hash, 'roundtrip_decrypted_data_sha256': roundtrip_plain_hash, 'decrypted_data_byte_identical': True, 'existing_extracted_root_ranges_checked': len(checked), 'root_ranges': checked, 'source_iso_modified': False}
    (WORK / 'audit' / 'pgd_roundtrip_validation_20261203.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
