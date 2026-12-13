from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import zipfile
WORK = Path(_ptp_config.value('input_fdc93c936d'))
HERE = WORK / 'layout_v104'
sys.path.insert(0, _ptp_config.value('input_f922f10962'))
sys.path.insert(0, _ptp_config.value('input_d96528f0e3'))
import nca_stream_romfs as ns
import nso_x
from Crypto.Cipher import AES
from Crypto.Util import Counter
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN

def extract_main():
    output = HERE / 'main.nso'
    if output.exists():
        return output.read_bytes()
    intake = json.loads((WORK / 'intake.json').read_text('utf-8'))
    source = Path(intake['base_nsp']['path'])
    src = ns.Src(str(source))
    entries = ns.parse_pfs0(src)
    tk = next((row for row in entries if row[0].endswith('.tik')))
    ticket = src.read_at(tk[1], tk[2])
    program = max((row for row in entries if row[0].endswith('.nca')), key=lambda row: row[2])
    keys = ns.SN.load_keys(_ptp_config.value('input_d3754c1329'))
    with contextlib.redirect_stdout(io.StringIO()):
        nca = ns.Nca(str(source), program[1], keys, ticket)

    def decoded_section(sid, offset, length, mode):
        if mode != 'hdr_little':
            return nca._dec(sid, offset, length, mode)
        start = nca.secs[sid][0]
        ctr8 = nca.hdr[1024 + sid * 512 + 320:1024 + sid * 512 + 328]
        initial = int.from_bytes(ctr8, 'little') << 64 | (start + offset) // 16
        encrypted = nca.src.read_at(start + offset, length)
        return AES.new(nca.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=initial)).decrypt(encrypted)
    found = []
    for sid, (start, end) in enumerate(nca.secs):
        if end <= start or end - start > 67108864:
            continue
        for mode in ('hdr', 'hdr_little', 'p02', 'hdr_rel', 'zero'):
            decoded = decoded_section(sid, 0, min(end - start, 4194304), mode)
            pos = 0
            while True:
                pos = decoded.find(b'PFS0', pos)
                if pos < 0:
                    break
                count, string_size = struct.unpack_from('<II', decoded, pos + 4)
                if 1 <= count <= 100 and 0 < string_size < 65536:
                    table = decoded[pos + 16 + count * 24:pos + 16 + count * 24 + string_size]
                    data_offset = pos + 16 + count * 24 + string_size
                    for i in range(count):
                        off, size, name_offset, _ = struct.unpack_from('<QQII', decoded, pos + 16 + i * 24)
                        name = table[name_offset:].split(b'\x00', 1)[0]
                        if name == b'main' and size < 67108864:
                            absolute = data_offset + off
                            block = absolute & ~15
                            pad = absolute - block
                            image = decoded_section(sid, block, pad + size + 15 & ~15, mode)[pad:pad + size]
                            if image.startswith(b'NSO0'):
                                found.append(image)
                pos += 4
    assert len(found) == 1, len(found)
    output.write_bytes(found[0])
    return found[0]

def ips_records(blob):
    assert blob.startswith(b'PATCH')
    pos = 5
    records = []
    while blob[pos:pos + 3] != b'EOF':
        address = int.from_bytes(blob[pos:pos + 3], 'big')
        size = int.from_bytes(blob[pos + 3:pos + 5], 'big')
        pos += 5
        if size:
            data = blob[pos:pos + size]
            pos += size
        else:
            count = int.from_bytes(blob[pos:pos + 2], 'big')
            data = bytes([blob[pos + 2]]) * count
            pos += 3
        records.append((address, data))
    assert pos + 3 == len(blob)
    return records

def main():
    nso = extract_main()
    build = nso[64:96].hex().upper()
    assert build == '6212E3C0B61DE1F13500FD87CC863F1907C814BB000000000000000000000000'
    image = bytearray()
    segments = []
    flags = struct.unpack_from('<I', nso, 12)[0]
    for i, field in enumerate((16, 32, 48)):
        file, memory, size = struct.unpack_from('<III', nso, field)
        compressed_size = struct.unpack_from('<I', nso, 96 + 4 * i)[0]
        data = nso[file:file + (compressed_size if flags & 1 << i else size)]
        if flags & 1 << i:
            data = nso_x.lz4_block(data, size)
        assert len(data) == size
        if len(image) < memory + size:
            image.extend(b'\x00' * (memory + size - len(image)))
        image[memory:memory + size] = data
        segments.append({'memory': memory, 'size': size})
    (HERE / 'main_original.bin').write_bytes(image)
    source = Path(json.loads((WORK / 'soft_wrap_v103_audit.json').read_text('utf-8'))['release']['release'])
    with zipfile.ZipFile(source) as archive:
        member = next((n for n in archive.namelist() if n.endswith('.ips')))
        ips = archive.read(member)
    (HERE / 'baseline.ips').write_bytes(ips)
    records = ips_records(ips)
    dis = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    listings = []
    for addr, data in records:
        memory = addr - 256
        image[memory:memory + len(data)] = data
        listings.append(f'IPS {addr:#x} memory {memory:#x} length {len(data)}')
        listings.extend((f'{ins.address:08x}  {ins.bytes.hex()}  {ins.mnemonic} {ins.op_str}' for ins in dis.disasm(data, memory)))
    (HERE / 'main_baseline_patched.bin').write_bytes(image)
    (HERE / 'baseline_ips_disassembly.txt').write_text('\n'.join(listings) + '\n', 'utf-8')
    report = {'build_id': build, 'segments': segments, 'ips_sha256': hashlib.sha256(ips).hexdigest(), 'ips_member': member, 'records': [{'ips_offset': addr, 'memory': addr - 256, 'size': len(data)} for addr, data in records]}
    (HERE / 'native_input.json').write_text(json.dumps(report, indent=2), 'utf-8')
    print(json.dumps(report, indent=2))
if __name__ == '__main__':
    main()
