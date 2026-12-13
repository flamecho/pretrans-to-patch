"""Persist compact font-selection evidence; no firmware/executable payload is copied."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ff35f8a523 as _ptp_config
import hashlib
import json
import struct
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, str(W / 'pydeps'))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
OUT = Path(_ptp_config.value('input_2e5da03d23'))
MAIN = (W / 'main.elf').read_bytes()
PVF = (W / 'research/libpvf.elf').read_bytes()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def disasm(b, offset, end, address):
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    return '\n'.join((f'{i.address:08X}: {i.mnemonic} {i.op_str}' for i in md.disasm(b[offset:end], address)))

def main():
    assert struct.unpack_from('<I', PVF, 58716)[0] == 3813946555
    ordinal = (58716 - 58580) // 4
    open_va = struct.unpack_from('<I', PVF, 58784 + ordinal * 4)[0]
    assert open_va == 2164269861
    style_base_file = 59568
    style_stride = 216
    name_field = 144
    selected_index = 1
    name_at = style_base_file + style_stride * selected_index + name_field
    selected = PVF[name_at:name_at + 64].split(b'\x00')[0].decode('ascii')
    assert selected == 'jpn1.pvf'
    body = disasm(MAIN, 5432, 5444, 2164266072)
    assert 'movs r1, #1' in body and 'blx #0x810ce1ac' in body
    sections = {'game_resolution_and_open': disasm(MAIN, 5356, 5448, 2164265996), 'game_per_draw_size': disasm(MAIN, 6078, 6116, 2164266718), 'pvf_scePvfOpen_export': disasm(PVF, 9156, 9328, 2164269860), 'pvf_index_to_filename': disasm(PVF, 2470, 2526, 2164263174)}
    result = dict(title_id='PCSG00745', runtime_tested=False, original_main_sha256=sha(MAIN), pvf_library_sha256=sha(PVF), nid='E35434BB', export_va=hex(open_va), selected_index=selected_index, selected_file=selected, style_table_file_offset=hex(style_base_file), style_stride=style_stride, filename_offset=hex(name_field), source_font_is_system_font=True, firmware_files_distributed=False, disassembly=sections, note='ScePvfOpen passes index unchanged into its common opener; the common opener uses table + index*0xD8 + 0x90. The game ignores FindOptimumFont result and explicitly opens index 1.')
    (OUT / '原字体调用证据.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), 'utf-8')
    cache = Path(_ptp_config.value('input_5ad2c424b3'))
    manifest = json.loads(cache.read_text('utf-8-sig'))
    regular = Path(_ptp_config.value('input_c3df21dd8e'))
    row = next((r for r in manifest if r['name'] == regular.name))
    assert sha(regular.read_bytes()).lower() == row['sha256'].lower()
    provenance = dict(family='思源宋体简体中文', release='2.003R', selected_file=str(regular), sha256=sha(regular.read_bytes()), official_repository='https://github.com/adobe-fonts/source-han-serif', documented_source='https://raw.githubusercontent.com/adobe-fonts/source-han-serif/2.003R/OTF/SimplifiedChinese/SourceHanSerifSC-Regular.otf', license='SIL Open Font License 1.1', license_file=str(regular.parent / 'LICENSE.txt'), license_sha256=sha((regular.parent / 'LICENSE.txt').read_bytes()), cached_download_manifest=str(cache), network_attempt_this_task='Search returned no usable results; direct HTTPS fetch failed DNS resolution. Existing cache reused and hashed; no new download claimed.')
    (OUT / '中文字体来源.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), 'utf-8')
    print('Font-selection evidence and cached-font provenance validated.')
if __name__ == '__main__':
    main()
