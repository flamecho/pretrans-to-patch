"""Immutable NSO decompression and literal leads for current-title analysis."""
import hashlib
import json
import re
import struct
from pathlib import Path
import capstone
import lz4.block
WORK = Path(__file__).resolve().parents[1]
OUT = WORK / 'analysis/native'

def main():
    source = WORK / 'original/effective/exefs/main'
    data = source.read_bytes()
    assert data[:4] == b'NSO0'
    flags = struct.unpack_from('<I', data, 12)[0]
    segments, pieces = ([], [])
    for i, name in enumerate(('text', 'rodata', 'data')):
        file_off, va, size = struct.unpack_from('<3I', data, 16 + i * 16)
        compressed_size = struct.unpack_from('<I', data, 96 + i * 4)[0]
        body = data[file_off:file_off + (compressed_size if flags & 1 << i else size)]
        raw = lz4.block.decompress(body, uncompressed_size=size) if flags & 1 << i else body
        assert len(raw) == size
        digest = hashlib.sha256(raw).digest()
        if flags & 1 << i + 3:
            assert digest == data[160 + i * 32:192 + i * 32]
        segments.append({'name': name, 'va': va, 'size': size, 'sha256': digest.hex()})
        pieces.append((va, raw))
    flat = bytearray(max((va + len(b) for va, b in pieces)))
    for va, raw in pieces:
        flat[va:va + len(raw)] = raw
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'main.flat.bin').write_bytes(flat)
    strings = []
    start = segments[1]['va']
    end = start + segments[1]['size']
    pos = start
    while pos < end:
        finish = flat.find(b'\x00', pos, end)
        if finish < 0:
            break
        raw = bytes(flat[pos:finish])
        if raw:
            try:
                text = raw.decode('utf-8')
            except UnicodeDecodeError:
                pass
            else:
                if all((ord(c) >= 32 or c in '\r\n\t' for c in text)):
                    strings.append({'va': pos, 'text': text})
        pos = finish + 1
    (OUT / 'rodata_strings.json').write_text(json.dumps(strings, ensure_ascii=False, indent=2), encoding='utf-8')
    jp = [s for s in strings if re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', s['text'])]
    leads = [s for s in strings if re.search('MainText|SpeakerWnd|CharWriter|FontSize|SetText|TextBox|TextWindow|LineSpace|Backlog|NameEntry', s['text'])]
    report = {'source_sha256': hashlib.sha256(data).hexdigest(), 'build_id': data[64:96].hex(), 'segments': segments, 'japanese_utf8_candidates': jp, 'font_and_display_leads': leads, 'runtime_tested': False}
    (OUT / 'analysis.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    arm = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    arm64 = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    print('HEAD ARM', [(hex(i.address), i.mnemonic, i.op_str) for i in arm.disasm(flat[128:256], 128)][:10])
    print('HEAD ARM64', [(hex(i.address), i.mnemonic, i.op_str) for i in arm64.disasm(flat[128:256], 128)][:10])
    print(json.dumps({'segments': segments, 'jp': jp, 'leads': leads[:65]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
