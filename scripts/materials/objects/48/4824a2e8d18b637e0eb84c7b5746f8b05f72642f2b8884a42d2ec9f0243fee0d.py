raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_d92af74c00'))
from revision_common import *
from digit_ui_zh import UI_TRANSLATIONS
import struct, zipfile, lz4.block, re, ctypes
ADDITIONS = _ptp_config.value('additions_7dcb8e837c')
for number, han in ((1, '一'), (2, '二'), (3, '三'), (4, '四')):
    ADDITIONS[f'點中！ 還有{number}次！ '] = f'命中！还剩{han}次！'
ADDITIONS['點中5次！恭喜！\\已將$傭人看見了$加入$持有物品$中！'] = '点中五次！恭喜！\\已将$佣人看见了$加入$持有物品$！'

def decode(nso):
    flags = struct.unpack_from('<I', nso, 12)[0]
    sections = []
    flat = bytearray()
    for index, offset in enumerate((16, 32, 48)):
        fileoff, addr, size = struct.unpack_from('<III', nso, offset)
        csize = struct.unpack_from('<I', nso, 96 + 4 * index)[0]
        raw = nso[fileoff:fileoff + (csize if flags & 1 << index else size)]
        plain = lz4.block.decompress(raw, uncompressed_size=size) if flags & 1 << index else raw
        assert len(plain) == size
        assert sha(plain) == nso[160 + 32 * index:192 + 32 * index].hex()
        sections.append((addr, plain))
        flat.extend(b'\x00' * (addr - len(flat)))
        flat.extend(plain)
    return (sections, flat)

def rebuild(original, sections):
    header = bytearray(original[:256])
    flags = struct.unpack_from('<I', header, 12)[0]
    nameoff = struct.unpack_from('<I', header, 28)[0]
    namesize = struct.unpack_from('<I', header, 44)[0]
    output = bytearray(header) + original[nameoff:nameoff + namesize]
    struct.pack_into('<I', header, 28, 256)
    for index, (addr, raw) in enumerate(sections):
        compressed = lz4.block.compress(bytes(raw), store_size=False, mode='high_compression', compression=12) if flags & 1 << index else bytes(raw)
        output.extend(b'\x00' * (-len(output) % 4096))
        struct.pack_into('<I', header, (16, 32, 48)[index], len(output))
        struct.pack_into('<I', header, 96 + 4 * index, len(compressed))
        header[160 + 32 * index:192 + 32 * index] = bytes.fromhex(sha(raw))
        output.extend(compressed)
    output[:256] = header
    return bytes(output)

def main():
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf8'))
    source = (WORK / 'exefs/main').read_bytes()
    with zipfile.ZipFile(intake['baseline']['path']) as package:
        baseline = package.read('atmosphere/contents/01009a60205de000/exefs/main')
    source_sections, source_flat = decode(source)
    baseline_sections, flat = decode(baseline)
    assert source_sections[0] == baseline_sections[0] and source_sections[2] == baseline_sections[2]
    rows = json.loads((REPORT / 'native-literal-candidates.json').read_text('utf8'))['strings']
    patches = dict(UI_TRANSLATIONS)
    patches.update(ADDITIONS)

    def simplified(text):
        fn = ctypes.windll.kernel32.LCMapStringEx
        fn.argtypes = [ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ssize_t]
        count = fn('zh-CN', 33554432, text, len(text), None, 0, None, None, 0)
        assert count > 0
        buffer = ctypes.create_unicode_buffer(count + 1)
        assert fn('zh-CN', 33554432, text, len(text), buffer, count, None, None, 0) == count
        return buffer[:count]
    for item in rows:
        text = item['text']
        if text in patches or not re.search('[一-鿿]', text):
            continue
        assert not re.search('[ぁ-ゖァ-ヺ]', text), ('UNREVIEWED_JAPANESE_NATIVE', text)
        converted = simplified(text)
        if '奶茶館Pechka' in text:
            converted = converted.replace(_ptp_config.value('original_text_ed8ae61454'), _ptp_config.value('replacement_text_8d571305e1')).replace('\u3000', '', 1).replace('什麽', '什么')
        if converted != text:
            patches[text] = converted
    edits = []
    for item in rows:
        jp = item['text']
        target = patches.get(jp)
        if target is None:
            continue
        if jp != '紘可' and (jp in UI_TRANSLATIONS or jp in ADDITIONS):
            parts = re.split('(%s)', target)
            target = ''.join((p if p == '%s' else ''.join((chr(ord(c) + 65248) if c.isascii() and c.isalnum() else c for c in p)) for p in parts))
        start = item['address']
        owned = len(jp.encode('utf8'))
        encoded = target.encode('utf8')
        assert source_flat[start:start + owned] == jp.encode('utf8')
        assert len(encoded) <= owned, (jp, target, owned, len(encoded))
        current = bytes(flat[start:start + owned]).split(b'\x00', 1)[0].decode('utf8')
        if jp in UI_TRANSLATIONS:
            assert current == UI_TRANSLATIONS[jp], (jp, current)
        else:
            assert current in (jp, target), (jp, current)
        flat[start:start + owned] = encoded + b'\x00' * (owned - len(encoded))
        edits.append({'address': start, 'hex': hex(start), 'owned_bytes': owned, 'japanese': jp, 'previous': current, 'chinese': target, 'changed_from_baseline': current != target, 'consumer_refs': item['refs'], 'provenance': 'existing_baseline_translation' if jp in UI_TRANSLATIONS else 'current_model_translation' if jp in ADDITIONS else 'local_simplification_of_existing_chinese_literal'})
    assert set(UI_TRANSLATIONS) <= set((e['japanese'] for e in edits))
    assert set(ADDITIONS) <= set((e['japanese'] for e in edits))
    reconstructed = bytearray(flat)
    for e in edits:
        st = e['address']
        raw = e['japanese'].encode('utf8')
        reconstructed[st:st + e['owned_bytes']] = raw
    assert reconstructed == source_flat, 'Unexpected native changes outside owned UI literal spans'
    sections = [(addr, bytes(flat[addr:addr + len(raw)])) for addr, raw in source_sections]
    built = rebuild(source, sections)
    reread_sections, reread = decode(built)
    assert reread == flat
    path = WORK / 'release_payload/atmosphere/contents/01009a60205de000/exefs/main'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(built)
    save(REPORT / 'native-ui-translation-ledger.json', {'strings': edits, 'count': len(edits), 'new_or_revised_strings': sum((e['changed_from_baseline'] for e in edits)), 'source_nso_sha256': sha(source), 'baseline_nso_sha256': sha(baseline), 'patched_nso_sha256': sha(built), 'build_id': source[64:96].hex(), 'all_non_literal_bytes_preserved': True, 'runtime_tested': False, 'known_exclusions': 'Image-contained text excluded as requested. Inherited Chinese native literals simplified conservatively without claiming direct reachability; all their offsets and text controls retained.'})
    print('Native UI strings', len(edits), 'new/revised', sum((e['changed_from_baseline'] for e in edits)))
if __name__ == '__main__':
    main()
