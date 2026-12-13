"""Read original local modules for static analysis, without running Vita3K.

Uses the existing psvdec reader and the user's local title license in memory.
No license material is printed or written to analysis reports.
"""
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import struct
import sys
import zlib
from project import WORK, SOURCE, DEPS, log, save, sha
sys.path.insert(0, str(DEPS))
sys.path.insert(0, str(WORK / 'diagnostic_deps'))
sys.path.insert(0, _ptp_config.value('input_3431498a8e'))
import sceutils
from scetypes import SceHeader, SelfHeader, AppInfoHeader, SceRIF
from Crypto.Cipher import AES
from Crypto.Util import Counter

def decode(path, license_bytes):
    raw = path.read_bytes()
    sce = SceHeader(raw[:SceHeader.Size])
    header = SelfHeader(raw[32:32 + SelfHeader.Size])
    app_info = AppInfoHeader(raw[header.appinfo_offset:header.appinfo_offset + 32])
    with path.open('rb') as stream:
        segments = sceutils.get_segments(stream, sce, app_info.sys_version, app_info.self_type, 0, license_bytes, True)
    elf = raw[header.elf_offset:header.elf_offset + 52]
    assert elf[:7] == b'\x7fELF\x01\x01\x01'
    count = struct.unpack_from('<H', elf, 44)[0]
    phdrs = raw[header.phdr_offset:header.phdr_offset + count * 32]
    assert count == len(segments)
    payloads = {}
    for segment in segments.values():
        assert segment.idx not in payloads
        ph = struct.unpack_from('<8I', phdrs, segment.idx * 32)
        packed = raw[segment.offset:segment.offset + segment.size]
        assert len(packed) == segment.size
        ctr = Counter.new(128, initial_value=int.from_bytes(segment.iv, 'big'))
        clear = AES.new(segment.key, AES.MODE_CTR, counter=ctr).decrypt(packed)
        if segment.compressed:
            inflater = zlib.decompressobj()
            decoded = inflater.decompress(clear, ph[4] + 1)
            assert inflater.eof and (not inflater.unconsumed_tail)
        else:
            decoded = clear
        assert len(decoded) == ph[4]
        payloads[segment.idx] = decoded
    extent = max((struct.unpack_from('<8I', phdrs, i * 32)[1] + len(payloads[i]) for i in range(count)))
    output = bytearray(extent)
    output[:52] = elf
    output[52:52 + len(phdrs)] = phdrs
    end = 52 + len(phdrs)
    rows = []
    for i in sorted(payloads, key=lambda k: struct.unpack_from('<I', phdrs, k * 32 + 4)[0]):
        ph = struct.unpack_from('<8I', phdrs, i * 32)
        offset, size = (ph[1], ph[4])
        assert offset >= end and offset + size <= extent
        output[offset:offset + size] = payloads[i]
        end = offset + size
        rows.append({'index': i, 'type': ph[0], 'offset': offset, 'vaddr': ph[2], 'filesz': size, 'memsz': ph[5], 'sha256': hashlib.sha256(payloads[i]).hexdigest()})
    return (bytes(output), rows)

def main():
    out = WORK / 'diagnostic_native_source_20261205'
    assert not out.exists(), 'Do not overwrite an existing native decode.'
    out.mkdir()
    license_bytes = SceRIF((SOURCE / 'work.bin').read_bytes()).klicense
    results = []
    for name in ['MonoAssembliesPSP2', 'mono-vita']:
        source = WORK / 'dec/Media/Modules' / (name + '.suprx')
        decoded, rows = decode(source, license_bytes)
        target = out / (name + '.elf')
        target.write_bytes(decoded)
        assert target.read_bytes() == decoded
        results.append({'source': str(source), 'source_sha256': sha(source), 'elf': str(target), 'elf_sha256': sha(target), 'elf_bytes': len(decoded), 'segments': rows})
    save(out / 'decode_readback.json', {'modules': results, 'runtime_tested': False, 'purpose': 'Unrelocated source bytes for native AOT analysis.', 'license_or_key_data_exported': False})
    log(_ptp_config.value('text_data_e350a40cf9'))
    for result in results:
        print(result['elf'], result['elf_bytes'], result['elf_sha256'])
if __name__ == '__main__':
    main()
