"""Version-locked marked-text preparation, explicit wrapping, and visible literals."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from project import *
from supplement_translations import NATIVE as TRANSLATIONS
from build_beasts_wrap import HOOKS, NATIVE as NATIVE_SYMBOLS
from build_ghp_native_wrap import branch, compile_scattered

def main():
    source = (TOOLS / 'beasts_native_wrap.S').read_text('utf-8')
    start = source.index('    ldp s2, s3, [x1, #0x10]', source.index('place_tracking_ready:'))
    end = source.index('.global beasts_punctuation', start)
    source = source[:start] + '    // Script-authored soft breaks are processed by the normal parser.\n    // Keep tracking and marker preparation; omit width-triggered insertion.\nplace_original:\n    b native_place_continue\n\n' + source[end:]
    source = source.replace('add w15, w15, #46', 'add w15, w15, #48').replace('add w12, w12, #46', 'add w12, w12, #48')
    assembly = WORK / 'beasts_explicit_wrap.S'
    assembly.write_text(source, encoding='utf-8')
    output = WORK / 'native_v101'
    output.mkdir(exist_ok=True)
    image = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    assert nso[64:96].hex().upper() == BUILD_ID
    text_size, = struct.unpack_from('<I', nso, 24)
    assembly.write_text('\n'.join((r for r in source.splitlines() if not r.strip().startswith('//'))) + '\n', encoding='utf-8')
    patches, symbols, units = compile_scattered(image, text_size, assembly=assembly, output=output, native_symbols=NATIVE_SYMBOLS, globals_=tuple((r[1] for r in HOOKS.values())))
    for address, (expected, symbol, link) in HOOKS.items():
        assert struct.unpack_from('<I', image, address)[0] == expected
        patches.append((address, branch(address, symbols[symbol], link)))
    candidates = {r['offset']: r for r in load(WORK / 'surface_discovery/native_strings.json')}
    translations = []
    for address, target in TRANSLATIONS.items():
        item = candidates[address]
        original = item['text'].encode() + b'\x00'
        replacement = target.encode() + b'\x00'
        assert image[address:address + len(original)] == original
        assert len(replacement) <= len(original) and (not item['interior_code_refs'])
        assert item['code_refs'] or item['data_refs']
        if address == 2446248:
            assert len(replacement) - 1 == 16
        replacement = replacement.ljust(len(original), b'\x00')
        patches.append((address, replacement))
        translations.append(dict(item, target=target, patched_bytes=len(replacement)))
    result = bytearray(image)
    ips = bytearray(b'PATCH')
    last = 0
    for address, data in sorted(patches):
        assert last <= address and address + len(data) <= len(image)
        assert len(data) < 65536
        ips.extend((address + 256).to_bytes(3, 'big') + len(data).to_bytes(2, 'big') + data)
        result[address:address + len(data)] = data
        last = address + len(data)
    ips.extend(b'EOF')
    (output / (BUILD_ID + '.ips')).write_bytes(ips)
    (output / 'main.patched.flat').write_bytes(result)
    save(output / 'proof.json', {'build_id': BUILD_ID, 'source_sha256': sha(image), 'patched_sha256': sha(result), 'ips_sha256': sha(ips), 'source_offset_bias': 256, 'symbols': symbols, 'helper_instructions': len(units), 'translations': translations, 'auto_wrap': False, 'marker_cleanup': True, 'soft_break_control': '#n', 'tracking_minimum': 2, 'font_advance': 48, 'ordinary_frame': [32, 928], 'right_inner': 896, 'normal_log_safe_right': 844, 'normal_log_text_x': 181, 'normal_log_width': 663, 'body_safe_bottom': 536, 'line_anchor': 2, 'runtime_tested': False})
    progress('新版IPS已生成：保留原生姓名/控制码与内部标记准备路径，禁用额外自动折行，由脚本软换行控制；已补译19处有活动引用的保存/章节信息。')
if __name__ == '__main__':
    main()
