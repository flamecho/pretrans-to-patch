"""Read this update's ExeFS for text-consumer evidence; never execute game code."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from pathlib import Path
import hashlib
import json
import re
import struct
import sys
from intake import ROOT, REPORT, SCRIPTS, progress, save
from read_native_resources import open_package
import bktr_romfs as B
from nso_x import lz4_block

def main():
    output = ROOT / 'native_exefs'
    assert not output.exists()
    keys = B.load_keys(_ptp_config.value('input_79ff79f3a8'))
    package, = (ROOT / 'packages').glob('*[v131072]*.nsp') if False else [p for p in (ROOT / 'packages').glob('*.nsp') if '[v131072]' in p.name]
    nca, cnmt, identity = open_package(package, keys, 'update')
    output.mkdir()
    records = []
    try:
        for si, (start, end) in enumerate(nca.secs):
            if end <= start or nca.fsh[si][3] != 2:
                continue
            section = B.SecReader(nca, si).read(0, end - start)
            base = section.find(b'PFS0')
            assert base >= 0
            count, strings_len = struct.unpack_from('<II', section, base + 4)
            names = base + 16 + count * 24
            payload = names + strings_len
            for i in range(count):
                offset, size, name_index = struct.unpack_from('<QQI', section, base + 16 + i * 24)
                name_start = names + name_index
                name = section[name_start:section.index(b'\x00', name_start)].decode()
                data = section[payload + offset:payload + offset + size]
                assert len(data) == size and Path(name).name == name
                (output / name).write_bytes(data)
                record = {'name': name, 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
                if data[:4] == b'NSO0':
                    flags = struct.unpack_from('<I', data, 12)[0]
                    image = bytearray()
                    segments = []
                    for k in range(3):
                        off, va, length = struct.unpack_from('<III', data, 16 + k * 16)
                        compressed_length = struct.unpack_from('<I', data, 96 + k * 4)[0]
                        raw = data[off:off + (compressed_length if flags & 1 << k else length)]
                        segment = lz4_block(raw, length) if flags & 1 << k else raw
                        assert len(segment) == length
                        digest = hashlib.sha256(segment).digest()
                        if flags & 1 << k + 3:
                            assert digest == data[160 + k * 32:192 + k * 32]
                        if len(image) < va + length:
                            image.extend(bytes(va + length - len(image)))
                        image[va:va + length] = segment
                        segments.append({'va': va, 'size': length, 'sha256': digest.hex()})
                    (output / (name + '.memory.bin')).write_bytes(image)
                    literals = []
                    for match in re.finditer(b'[^\\x00]{3,}\\x00', image):
                        try:
                            text = match.group()[:-1].decode('utf-8')
                        except UnicodeDecodeError:
                            continue
                        if any(('ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ' or '一' <= c <= '鿿' for c in text)):
                            literals.append({'va': match.start(), 'text': text})
                    save(output / (name + '.japanese_candidates.json'), literals)
                    record.update({'build_id': data[64:96].hex(), 'segments': segments, 'japanese_candidates': len(literals)})
                records.append(record)
        save(REPORT / '原生显示消费者输入身份.json', {'program': identity, 'files': records, 'runtime_tested': False})
        progress('已静态读取1.0.2更新的ExeFS并核对NSO各段哈希；正在核定正文/选项/回看实际显示调用与原生系统文字候选，未执行游戏。')
        print(json.dumps(records, ensure_ascii=False, indent=2))
    finally:
        nca.f.close()
if __name__ == '__main__':
    main()
