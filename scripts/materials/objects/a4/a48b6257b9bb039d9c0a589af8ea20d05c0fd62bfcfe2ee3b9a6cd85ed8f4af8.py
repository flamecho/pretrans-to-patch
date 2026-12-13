"""Independent authentication and private readback; never serializes keys."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
import hashlib
import json
import sys
from script_native import W
sys.path[:0] = [str(W / 'deps'), _ptp_config.value('input_3ec2bba70f'), _ptp_config.value('input_1533da7b37')]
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

def prepare_original():
    source = W / 'source/PSP_GAME/INSDIR/DATA0.DNS'
    raw = source.read_bytes()
    header = pgd.header_desc(raw)
    result, unused = pgd.decrypt_range(raw, 0, header['file_size'] + 15 & ~15, header)
    original = W / 'build/DATA0.original.decrypted.cpk'
    original.write_bytes(result[:header['file_size']])
    assert original.read_bytes() == (W / 'source/PSP_GAME/USRDIR/CPK/DATA0.CPK').read_bytes()
    proof = verify(source, original)
    (W / 'build/original_dns_mirror_proof.json').write_text(json.dumps(proof, indent=2), encoding='utf8')
    print(json.dumps(proof, indent=2))

def verify_final():
    assert (W / 'build/EBOOT.edited.elf').read_bytes() == (W / 'build/EBOOT.readback.elf').read_bytes()
    proof = dict(original=verify(W / 'source/PSP_GAME/INSDIR/DATA0.DNS', W / 'build/DATA0.original.decrypted.cpk'), rebuilt=verify(W / 'build/DATA0.rebuilt.DNS', W / 'build/DATA0.disc.CPK'), eboot_native_container_readback_exact=True, runtime_tested=False)
    assert proof['original']['block_size'] == proof['rebuilt']['block_size']
    proof['original_metadata_block_size_preserved'] = True
    (W / 'build/crypto_readback_proof.json').write_text(json.dumps(proof, indent=2), encoding='utf8')
    print(json.dumps(proof, indent=2))
if __name__ == '__main__':
    prepare_original() if '--original' in sys.argv else verify_final()
