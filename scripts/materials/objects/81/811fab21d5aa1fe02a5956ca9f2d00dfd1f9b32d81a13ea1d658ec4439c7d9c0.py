"""Independent Python authentication/readback; never export per-title secrets."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, _ptp_config.value('input_bd57347f73'))
import btf_pgd as pgd

def verify(path, plain):
    raw = path.read_bytes()
    h = pgd.header_desc(raw)
    assert h['key_index'] == h['drm_type'] == 1
    assert h['mac80'] and pgd.mac_of(raw[:112], h['vkey']) == raw[112:128]
    assert h['file_size'] == plain.stat().st_size and h['data_offset'] == 144
    aligned = h['file_size'] + 15 & ~15
    count = (aligned + h['block_size'] - 1) // h['block_size']
    table = raw[144 + aligned:]
    assert len(table) == count * 16
    assert pgd.mac_of(table, h['vkey']) == raw[96:112]
    for i in range(count):
        start = i * h['block_size']
        block = raw[144 + start:144 + min(start + h['block_size'], aligned)]
        assert pgd.mac_of(block, h['vkey']) == table[i * 16:(i + 1) * 16], i
    digest = hashlib.sha256()
    with plain.open('rb') as stream:
        for off in range(0, aligned, 1024 * 1024):
            data, _ = pgd.decrypt_range(raw, off, min(1024 * 1024, aligned - off), h)
            useful = data[:max(0, min(len(data), h['file_size'] - off))]
            assert stream.read(len(useful)) == useful, off
            digest.update(useful)
    return dict(file=path.name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), plaintext_sha256=digest.hexdigest(), data_size=h['file_size'], block_size=h['block_size'], authenticated_blocks=count, header_macs=True, table_mac=True, all_block_macs=True, plaintext_exact=True)
if __name__ == '__main__':
    noop = WORK / 'build/INSTALL.noop.DNS'
    assert noop.read_bytes() == (WORK / 'original/INSTALL.DNS').read_bytes()
    proof = dict(noop_exact=True, original=verify(noop, WORK / 'original/INSTALL.DNS.decrypt'), rebuilt=verify(WORK / 'build/INSTALL.rebuilt.DNS', WORK / 'build/INSTALL.rebuilt.cpk'), eboot_decrypted_exact=(WORK / 'build/EBOOT.ELF').read_bytes() == (WORK / 'build/EBOOT.readback.ELF').read_bytes(), runtime_tested=False)
    assert proof['eboot_decrypted_exact']
    (WORK / 'reports/crypto_readback_proof.json').write_text(json.dumps(proof, indent=2), encoding='utf-8')
    print(json.dumps(proof, indent=2))
