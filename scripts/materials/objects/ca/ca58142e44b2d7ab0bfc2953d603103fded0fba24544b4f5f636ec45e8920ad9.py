"""Capture installed files and check the installed loader's static contract.

Reads user installation only. This does not execute a game/emulator or establish
the cause of the Windows crash without a stack or pre-crash loading log.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import hashlib
import json
import struct
import sys
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'pydeps'))
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
APP = Path(_ptp_config.value('input_d584479837'))
EMU = Path(_ptp_config.value('input_6f4b000f26'))
REPORT = Path(_ptp_config.value('input_8fa164379a'))

def sha(data):
    return hashlib.sha256(data).hexdigest()
expected = {'data.cpk': '1cd8ac263c6c6632383b3c84c63b06b7871619de79a420a9025d3cb89cc26ac2', 'eboot.bin': 'e63f5fdbdbdd2df61b52a8ae71036f358cd849c10079c6c33eeff9aa47b8a961', 'zhfont.otf': '91d0c32d0eeb1d8ef09abeeca910089ee10ba4ad7074a549818c6d2657c15262', 'sce_sys/param.sfo': 'b0bbc672ad953f75d4a6b0de33d933fc16efa66413eb62425ea54374192cde16'}
files = []
for rel, digest in expected.items():
    path = APP / rel
    data = path.read_bytes()
    files.append({'relative_path': rel, 'size': len(data), 'sha256': sha(data), 'expected_match': sha(data) == digest})
raw = (APP / 'eboot.bin').read_bytes()
intended = (WORK / 'native/patched.elf').read_bytes()
elf_at, ph_at = struct.unpack_from('<QQ', raw, 64)
seg_at = struct.unpack_from('<Q', raw, 88)[0]
phnum = struct.unpack_from('<H', raw, elf_at + 44)[0]
assert raw[:4] == b'SCE\x00' and struct.unpack_from('<I', raw, 4)[0] == 3
assert struct.unpack_from('<H', raw, 10)[0] == 1
assert raw[elf_at:elf_at + 52] == intended[:52]
segments = []
for i in range(phnum):
    p = struct.unpack_from('<8I', raw, ph_at + i * 32)
    pos, packed, compression, encryption = struct.unpack_from('<4Q', raw, seg_at + i * 32)
    assert encryption == 2 and compression == 2
    assert pos + packed <= len(raw)
    plain = zlib.decompress(raw[pos:pos + packed])
    assert len(plain) == p[4] and plain == intended[p[1]:p[1] + p[4]]
    segments.append({'index': i, 'type': hex(p[0]), 'compression': compression, 'encryption': encryption, 'packed_size': packed, 'plain_size': len(plain), 'payload_matches_intended_elf': True})
exe = (EMU / 'Vita3K.exe').read_bytes()
pe = struct.unpack_from('<I', exe, 60)[0]
opt = pe + 24
sections = [struct.unpack_from('<8sIIIIIIHHI', exe, opt + struct.unpack_from('<H', exe, pe + 20)[0] + 40 * i) for i in range(struct.unpack_from('<H', exe, pe + 6)[0])]
base = struct.unpack_from('<Q', exe, opt + 24)[0]

def file_at(rva):
    s = next((s for s in sections if s[2] <= rva < s[2] + s[3]))
    return s[4] + rva - s[2]
exc_rva, exc_size = struct.unpack_from('<II', exe, opt + 112 + 3 * 8)
exc_at = file_at(exc_rva)
target_rva = 8538421
function = next((struct.unpack_from('<III', exe, p) for p in range(exc_at, exc_at + exc_size, 12) if struct.unpack_from('<I', exe, p)[0] <= target_rva < struct.unpack_from('<I', exe, p + 4)[0]))
begin, end, _ = function
md = Cs(CS_ARCH_X86, CS_MODE_64)
lines = []
for ins in md.disasm(exe[file_at(begin):file_at(end - 1) + 1], base + begin):
    lines.append(f'{ins.address:x} {ins.mnemonic} {ins.op_str}')
(WORK / 'diagnosis_20261205/pvf_wrapper.txt').write_text('\n'.join(lines) + '\n', 'utf-8')
result = {'recorded_at': datetime.now(timezone(timedelta(hours=8))).isoformat(), 'title_id': 'PCSG00745', 'installed_files': files, 'overlay_directories_present': [str(APP.parents[1] / folder / APP.name) for folder in ['patch', 'rePatch', 'addcont'] if (APP.parents[1] / folder / APP.name).exists()], 'emulator_exe_sha256': sha(exe), 'installed_self_segment_checks': segments, 'native_loader_static_findings': ['PE load_self VA 0x140cf0d84 compares segment encryption (u64) to 2.', 'PE load_self VA 0x140cf0f3a dispatches compression 2 to inflate helper 0x140cf2080.', 'Inflate helper reads segment descriptor offset and packed size, not header_length+p_offset.', 'All five installed SELF segments satisfy these descriptor fields and match intended patched ELF.', 'These findings do not prove module relocation, font allocation or execution success.'], 'crash_log': (EMU / 'vita3k.log').read_text('utf-8', errors='replace'), 'cause_confirmed': False, 'runtime_tested': False, 'live_installation_modified': False, 'next_required_evidence': 'Fresh failed launch log containing title identity and pre-crash loading messages; no current crash stack retained.'}
REPORT.mkdir(parents=True, exist_ok=True)
(REPORT / '安装与加载静态核查.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
print(json.dumps(result, ensure_ascii=False, indent=2))
