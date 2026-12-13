"""Prove the title-specific two-byte luminance/alpha path, not generic R16."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from common import *
import struct
import re
import importlib.util
receipt = json.loads(Path(_ptp_config.value('input_461d94b096')).read_text('utf8'))
deps = next((Path(i['payload']) / 'deps' for i in receipt['entries'] if i['original'].endswith('work\\makai_adoration_ns_20261207')))
sys.path.insert(0, str(deps))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
from PIL import Image
import UnityPy
from title_psarc import Psarc
raw = (W / 'eboot.elf').read_bytes()
delta = 2164260864 - 224
assert sha(raw) == '0452006bcef11cb1b125795529128291bc7aea002b1a095f695e7909652a1faa'
assert struct.unpack_from('<3I', raw, 16293704 + 9 * 12) == (9, 117452800, 9)
assert struct.unpack_from('<I', raw, 15775772 + 224 + 9 * 4)[0] == 2
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
md.skipdata = True
regions = [('row-byte-size', 1485570, 1485888), ('mip-size', 1311364, 1311824), ('native9-copy', 5653746, 5653822)]
lines = []
for title, va_start, va_end in regions:
    start = va_start + 224
    end = va_end + 224
    if title == 'native9-copy':
        start = va_start
        end = va_end
    lines.append('\n' + title)
    for address, size, mnem, op in md.disasm_lite(raw[start:end], start + delta):
        lines.append(f'{address - delta:08x} {address:08x} {raw[address - delta:address - delta + size].hex():10s} {mnem:8s} {op}')
(W / 'native-la88-size-copy.txt').write_text('\n'.join(lines), 'utf8')
env = UnityPy.load(str(W / 'baseline/Media/resources.assets'))
objects = {o.path_id: o for o in env.objects}
data = bytes(objects[10].read_typetree()['image data'])
assert data[0::4] == data[1::4] == data[2::4]
alpha = data[3::4]
lum = data[0::4]
packed = bytearray(len(data) // 2)
packed[0::2] = alpha
packed[1::2] = lum
for a in range(256):
    for l in range(256):
        word = a | l << 8
        channel_r = word & 255
        channel_g = word >> 8 & 255
        assert (channel_g, channel_g, channel_g, channel_r) == (l, l, l, a)
restored = bytearray(len(data))
restored[0::4] = packed[1::2]
restored[1::4] = packed[1::2]
restored[2::4] = packed[1::2]
restored[3::4] = packed[0::2]
assert restored == data
archive = Psarc(OLD / 'accepted-v022/app' / TITLE / 'archive.psarc')
owners = []
name_refs = []
for name in archive.names:
    if name.endswith('.resS'):
        continue
    content = archive.read(name)
    if b'resources.assets.resS' in content:
        name_refs.append(name)
    e = env if name == 'Media/resources.assets' else UnityPy.load(content)
    for obj in e.objects:
        if obj.type.name not in ['Texture2D', 'Mesh', 'AudioClip']:
            continue
        tree = obj.read_typetree()
        if tree.get('m_StreamData', {}).get('size'):
            owners.append(dict(member=name, pid=obj.path_id, stream=tree['m_StreamData']))
assert not owners and (not name_refs), (owners, name_refs)
stream = archive.read('Media/resources.assets.resS')
assert len(stream) == 8388608
ref = (W / 'references/texture_formats.cpp').read_text('utf8')
vk = (W / 'references/gxm_to_vulkan.cpp').read_text('utf8')
assert re.search('swizzle_rggg\\[4\\]\\s*=\\s*\\{ GL_GREEN, GL_GREEN, GL_GREEN, GL_RED \\}', ref)
assert 'return swizzle_gggr;' in vk
proof = dict(status='PASS_TITLE_NATIVE_LA88_MAPPING_AND_EXACT_ATLAS_ROUNDTRIP', selected_unity_serialized_format=9, platform_specific=True, generic_UnityPy_R16_decoder_is_not_PSV_semantics=True, native_gxm_format='0x07003000 / U8U8_RGGG', source_eboot_sha256='bc7ddd563813e973ec884209b4a140c1c5d5f521bf651cdb70e62e81df7d0c94', eboot_table_file_offset=16293704 + 9 * 12, table_row=[9, 117452800, 9], native_row_bytes_per_pixel=2, native_row_bytes_4096=8192, upload_path='0x81564412 checks 9; 0x8156441e calls row byte size; 0x81564442..0x8156445c copies native rows without packed-color conversion', byte_layout=['alpha8', 'luminance8'], sample_rgba=['luminance8', 'luminance8', 'luminance8', 'alpha8'], actual_grayscale_all_pixels=True, all_65536_byte_pairs_roundtrip=True, all_actual_rgba_pixels_roundtrip=True, baseline_rgba_sha256=sha(data), packed_sha256=sha(packed), before_bytes=len(data), after_bytes=len(packed), every_serialized_psarc_member_stream_reference_audited=True, existing_stream_owners=owners, original_unreferenced_stream_bytes=len(stream), runtime_tested=False, gpu_verified=False, caveat='Static native-format proof only; hardware/emulator appearance and save behavior require player retest.')
save(W / 'native-la88-proof.json', proof)
print('\n'.join(lines))
print('isolated_cpu_engine_available', bool(importlib.util.find_spec('unicorn')))
log(_ptp_config.value('text_data_184e34e596'))
