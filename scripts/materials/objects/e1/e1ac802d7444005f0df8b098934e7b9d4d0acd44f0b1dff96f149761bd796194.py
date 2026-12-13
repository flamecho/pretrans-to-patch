"""Version-locked SRX Rev. font loader and native save-dialog captions.

No process is launched. Output is a C0 unsigned SELF for a compatible rePatch
environment; decoding/CPU checks do not prove hardware bootability.
"""
from __future__ import annotations
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
sys.path.insert(0, _ptp_config.value('input_263d90ce83'))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from read_vita_fself import decode_fself

def sha(b):
    return hashlib.sha256(b).hexdigest()

def blx(at, target):
    delta = target - (at + 4 & ~3)
    assert delta % 4 == 0 and -(1 << 24) <= delta < 1 << 24
    value = delta & 33554431
    s = value >> 24 & 1
    i1, i2 = (value >> 23 & 1, value >> 22 & 1)
    j1, j2 = (~(i1 ^ s) & 1, ~(i2 ^ s) & 1)
    a = 61440 | s << 10 | value >> 12 & 1023
    b = 49152 | j1 << 13 | j2 << 11 | value >> 1 & 2046
    out = struct.pack('<HH', a, b)
    ins, = list(Cs(CS_ARCH_ARM, CS_MODE_THUMB).disasm(out, at))
    assert ins.mnemonic == 'blx' and ins.op_str == f'#0x{target:x}', (out.hex(), ins.op_str)
    return out

def build():
    original = (W / 'main.elf').read_bytes()
    source_self = (W / 'dec/eboot.bin').read_bytes()
    elf = bytearray(original)
    changes = []

    def edit(offset, before, after, purpose):
        assert len(before) == len(after) and elf[offset:offset + len(before)] == before
        elf[offset:offset + len(after)] = after
        changes.append(dict(offset=hex(offset), length=len(before), purpose=purpose, before=before.hex(), after=after.hex()))
    nid_at = 849764
    nids = list(struct.unpack_from('<13I', elf, nid_at))
    assert nids == sorted(nids) and nids[9:12] == [3753277381, 3782678508, 3813946555]
    edit(nid_at + 9 * 4, struct.pack('<3I', *nids[9:12]), struct.pack('<3I', 3577041423, 3753277381, 3782678508), 'ScePvfOpenUserFile / SetEM / DoneLib, sorted import NIDs; pointers unchanged')
    for offset in [4902, 4932, 4964]:
        va = 2164260864 + offset - 224
        edit(offset, blx(va, 2165105052), blx(va, 2165105068), 'Preserve DoneLib at shifted import slot')
    edit(5346, blx(2164265986, 2165105036), blx(2164265986, 2165105052), 'Preserve original SetEM call and value at shifted import slot')
    start_va = 2164266026
    path_va = 2164266040
    path = b'app0:/zhfont.otf\x00'
    assert len(path) == 17
    code = struct.pack('<4H', 26920, 41218, 8705, 43777)
    code += blx(start_va + 8, 2165105036)
    code += struct.pack('<H', 57365)
    assert start_va + len(code) == path_va
    code += path
    if len(code) % 2:
        code += b'\x00'
    code += b'\x00\xbf' * ((58 - len(code)) // 2)
    assert len(code) == 58
    edit(5386, original[5386:5444], code, 'Load game-local approved font via scePvfOpenUserFile')
    for offset, source, target in [(924440, 'スカーレッドライダーゼクス Rev.', '红伤骑士X Rev.'), (924488, 'システムデータ', '系统数据')]:
        before = source.encode('utf-8') + b'\x00'
        after = target.encode('utf-8') + b'\x00'
        assert len(after) <= len(before)
        edit(offset, before, after.ljust(len(before), b'\x00'), 'Native save-dialog visible caption')
    allowed = set()
    for c in changes:
        off = int(c['offset'], 16)
        allowed.update(range(off, off + c['length']))
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(original, elf))))
    assert elf[850948:850948 + 13 * 4] == original[850948:850948 + 13 * 4]
    assert list(struct.unpack_from('<13I', elf, nid_at)) == sorted(struct.unpack_from('<13I', elf, nid_at))
    out = bytearray(len(source_self))
    segment_at = struct.unpack_from('<Q', source_self, 88)[0]
    count = struct.unpack_from('<H', elf, 44)[0]
    descriptors = [struct.unpack_from('<QQIIII', source_self, segment_at + i * 32) for i in range(count)]
    first = min((d[0] for d in descriptors))
    out[:first] = source_self[:first]
    struct.pack_into('<H', out, 8, 192)
    metadata_at = struct.unpack_from('<I', source_self, 12)[0]
    header_length = struct.unpack_from('<Q', source_self, 16)[0]
    out[metadata_at:header_length] = b'\x00' * (header_length - metadata_at)
    segments = []
    positions = sorted((d[0] for d in descriptors))
    for index, d in enumerate(descriptors):
        position = d[0]
        end = next((p for p in positions if p > position), len(source_self))
        ph = struct.unpack_from('<8I', elf, 52 + index * 32)
        plain = bytes(elf[ph[1]:ph[1] + ph[4]])
        level = 9 if index == 0 else 6
        packed = zlib.compress(plain, level)
        assert len(packed) <= end - position, (index, len(packed), end - position)
        out[position:position + len(packed)] = packed
        struct.pack_into('<QQIIII', out, segment_at + index * 32, position, len(packed), 2, 0, 2, 0)
        segments.append(dict(index=index, original_position=position, slot_bytes=end - position, packed_bytes=len(packed), plain_bytes=len(plain), compression_level=level))
    first_elf_payload = min((struct.unpack_from('<8I', elf, 52 + i * 32)[1] for i in range(count)))
    assert header_length + first_elf_payload == first
    assert 52 + count * 32 <= first_elf_payload
    out[header_length:first] = elf[:first_elf_payload]
    control_at, control_size = struct.unpack_from('<QQ', out, 104)
    cursor = control_at
    digest_updated = False
    while cursor < control_at + control_size:
        kind, size, more = struct.unpack_from('<IIQ', out, cursor)
        assert size >= 16
        if kind == 4:
            assert size == 80
            out[cursor + 36:cursor + 68] = hashlib.sha256(elf).digest()
            digest_updated = True
        cursor += size
        if not more:
            break
    assert digest_updated
    decoded, container_report = decode_fself(bytes(out))
    assert decoded == bytes(elf)
    dest = W / 'native_v0_1_2'
    dest.mkdir(exist_ok=False)
    (dest / 'patched.elf').write_bytes(elf)
    (dest / 'eboot.bin').write_bytes(out)
    report = dict(original_elf_sha256=sha(original), original_eboot_sha256=sha(source_self), output_elf_sha256=sha(elf), output_eboot_sha256=sha(out), original_segment_layout_preserved=True, import_stub_pointers_unchanged=True, import_nids_sorted=True, font_path=path[:-1].decode(), version='0.1.2', elf_prefix_at_header_length_matches=True, elf_prefix_offset=header_length, elf_prefix_bytes=first_elf_payload, vita3k_dump_reader_static_verified=True, changes=changes, segments=segments, container_readback=container_report, runtime_tested=False, bootability_verified=False, original_retail_authentication_valid=False, requires='Compatible unsigned SELF and rePatch loading environment')
    (dest / 'native_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({k: report[k] for k in ['output_eboot_sha256', 'font_path', 'runtime_tested', 'bootability_verified']}, ensure_ascii=False))
if __name__ == '__main__':
    build()
