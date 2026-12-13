"""Surgical ELF font/palette/UI edits in the original owned capacities."""
import hashlib
import json
from full_font import W, FullFont
from smooth_palette_v7 import native_patch, FILE_OFFSET

def main():
    original = (W / 'EBOOT.elf').read_bytes()
    assert hashlib.sha256(original).hexdigest() == 'b0231e64c4624e3d697e059c010fb8584534dc6866ecb66a03f9e28faaa8f06f'
    new = bytearray(original)
    writes = []

    def write(at, before, after, role):
        assert len(before) == len(after) and original[at:at + len(before)] == before
        assert not any((at < r['offset'] + r['length'] and r['offset'] < at + len(before) for r in writes))
        new[at:at + len(after)] = after
        writes.append(dict(offset=at, length=len(after), role=role, source_sha256=hashlib.sha256(before).hexdigest(), target_sha256=hashlib.sha256(after).hexdigest()))
    font_bytes = (W / 'build/N2_full_required.uf').read_bytes()
    original_font = (W / 'font_original.uf').read_bytes()
    assert original[1062464:1062464 + len(original_font)] == original_font
    assert len(font_bytes) <= len(original_font)
    write(1062464, original_font[:len(font_bytes)], font_bytes, 'approved_N2_font')
    old_code, new_code = native_patch()
    write(FILE_OFFSET, old_code, new_code, 'five_level_palette')
    font = FullFont(font_bytes, json.loads((W / 'build/character_keys.json').read_text('utf8')))
    ui = json.loads((W / 'translation/native_ui_frozen.json').read_text('utf8'))
    for row in ui:
        source = row['source'].encode('utf8' if row['encoding'] == 'utf8' else 'cp932') + b'\x00'
        assert len(source) == row['capacity']
        target = row['target'].encode('utf8') if row['encoding'] == 'utf8' else font.encode(row['target'])
        assert len(target) + 1 <= row['capacity']
        write(row['offset'], source, (target + b'\x00').ljust(row['capacity'], b'\x00'), 'native_display_literal')
    last = 0
    for r in sorted(writes, key=lambda r: r['offset']):
        at = r['offset']
        assert original[last:at] == new[last:at]
        last = at + r['length']
    assert original[last:] == new[last:] and len(original) == len(new)
    for row in ui:
        raw = bytes(new[row['offset']:row['offset'] + row['capacity']]).split(b'\x00')[0]
        decoded = raw.decode('utf8') if row['encoding'] == 'utf8' else font.decode(raw)
        assert decoded == row['target']
    result = W / 'build/EBOOT.edited.elf'
    result.write_bytes(new)
    report = dict(source_sha256=hashlib.sha256(original).hexdigest(), target_sha256=hashlib.sha256(new).hexdigest(), bytes=len(new), writes=writes, ui_literals=len(ui), segment_headers_identical=True, all_unowned_bytes_identical=True, font_sample_approved='N2-v7', runtime_tested=False)
    (W / 'build/elf_edit_proof.json').write_text(json.dumps(report, indent=2), encoding='utf8')
    print({k: v for k, v in report.items() if k != 'writes'})
if __name__ == '__main__':
    main()
