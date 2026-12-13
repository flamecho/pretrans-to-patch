"""Rebuild the authenticated DATA0 install mirror without exporting title keys."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_54f3a0874c as _ptp_config
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
from hyakki_intake import REPORT, WORK, progress, save_json, sha256
sys.path.insert(0, str(WORK / 'python_deps'))
from Crypto.Util.strxor import strxor
spec = importlib.util.spec_from_file_location('hyakki_pgd_crypto', Path(_ptp_config.value('input_d623766c3c')))
pgd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pgd)
CHUNK = 1024 * 1024

def rebuild(source, plain, target, noop):
    original = source.read_bytes()
    h = pgd.header_desc(original)
    assert h['key_index'] == h['drm_type'] == 1 and h['mac80']
    assert h['data_offset'] == 144
    data = plain.read_bytes()
    aligned = len(data) + 15 & ~15
    data = data.ljust(aligned, b'\x00')
    keymat = strxor(h['dkey'], h['vkey'])
    target.parent.mkdir(parents=True, exist_ok=True)
    macs = bytearray()
    with target.open('wb') as output:
        output.write(original[:144])
        for off in range(0, aligned, CHUNK):
            block = data[off:off + CHUNK]
            cipher = strxor(block, pgd.cipher_stream(keymat, off, len(block)))
            if noop:
                assert cipher == original[144 + off:144 + off + len(block)], off
            output.write(cipher)
            for i in range(0, len(cipher), h['block_size']):
                macs.extend(pgd.mac_of(cipher[i:i + h['block_size']], h['vkey']))
            if off and off % (64 * CHUNK) == 0:
                print('PGD rebuild', target.name, off // CHUNK, 'MiB', flush=True)
        output.write(macs)
        header = bytearray(original[:144])
        header_key = strxor(original[16:32], h['vkey'])
        desc = bytearray(strxor(original[48:96], pgd.cipher_stream(header_key, 0, 48)))
        struct.pack_into('<I', desc, 20, plain.stat().st_size)
        header[48:96] = strxor(desc, pgd.cipher_stream(header_key, 0, 48))
        header[96:112] = pgd.mac_of(macs, h['vkey'])
        header[112:128] = pgd.mac_of(header[:112], h['vkey'])
        header[128:144] = pgd.mac_of(header[:128], pgd.KEY1A90)
        output.seek(0)
        output.write(header)
    if noop:
        assert target.read_bytes() == original, 'No-op PGD rebuild is not byte-identical'

def verify(path, plain):
    raw = path.read_bytes()
    data = plain.read_bytes()
    h = pgd.header_desc(raw)
    assert h['key_index'] == h['drm_type'] == 1
    assert h['mac80'] and pgd.mac_of(raw[:112], h['vkey']) == raw[112:128]
    assert h['file_size'] == len(data) and h['data_offset'] == 144
    aligned = len(data) + 15 & ~15
    count = (aligned + h['block_size'] - 1) // h['block_size']
    table = raw[144 + aligned:]
    assert len(table) == count * 16
    assert pgd.mac_of(table, h['vkey']) == raw[96:112]
    for i in range(count):
        start = i * h['block_size']
        block = raw[144 + start:144 + min(start + h['block_size'], aligned)]
        assert pgd.mac_of(block, h['vkey']) == table[i * 16:(i + 1) * 16], i
    for off in range(0, aligned, CHUNK):
        actual, _ = pgd.decrypt_range(raw, off, min(CHUNK, aligned - off), h)
        assert actual[:max(0, min(len(actual), len(data) - off))] == data[off:off + len(actual)]
    return {'file': str(path), 'bytes': len(raw), 'sha256': sha256(raw), 'plaintext_sha256': sha256(data), 'data_size': len(data), 'block_size': h['block_size'], 'authenticated_blocks': count, 'header_macs': True, 'table_mac': True, 'all_block_macs': True, 'plaintext_exact': True}

def main():
    source = WORK / 'iso_extract/DATA0.DNS'
    original_plain = WORK / 'iso_extract/DATA0.cpk'
    new_plain = WORK / 'build/replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'
    noop = WORK / 'build/DATA0.noop.DNS'
    target = WORK / 'build/replacements/PSP_GAME/INSDIR/DATA0.DNS'
    rebuild(source, original_plain, noop, True)
    original_proof = verify(noop, original_plain)
    progress('DATA0.DNS无修改重建与原文件逐字节一致，原缓存header/table/全部块MAC及完整明文验证通过。')
    rebuild(source, new_plain, target, False)
    rebuilt_proof = verify(target, new_plain)
    independent_input = WORK / 'pgd_work/DATA0.rebuilt.DNS'
    if not independent_input.exists():
        import os
        os.link(target, independent_input)
    else:
        assert independent_input.read_bytes() == target.read_bytes()
    result = subprocess.run([_ptp_config.value('input_c324bfdd5a'), independent_input.name], cwd=independent_input.parent, capture_output=True, check=True)
    (WORK / 'pgd_work/rebuilt_decode.log').write_bytes(result.stdout + result.stderr)
    decoded = independent_input.with_name(independent_input.name + '.decrypt')
    assert decoded.read_bytes() == new_plain.read_bytes()
    save_json(REPORT / 'pgd_rebuild_proof.json', {'noop_exact': True, 'original': original_proof, 'rebuilt': rebuilt_proof, 'independent_c_decryption_exact': True, 'disc_cpk_and_install_plaintext_identical': True, 'runtime_tested': False})
    progress(f"DATA0.DNS译后缓存已重建，{rebuilt_proof['authenticated_blocks']}个块MAC、header/table与全明文通过，独立C解密器回读与新CPK逐字节一致。")
if __name__ == '__main__':
    main()
