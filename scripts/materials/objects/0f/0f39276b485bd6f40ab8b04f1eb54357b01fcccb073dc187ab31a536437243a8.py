"""Read-only font references, cell/ink metrics and native executable references."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import struct
import sys
import numpy as np
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from font_format import read_font, decode
WORK = Path(__file__).resolve().parent

def main():
    flat = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'exefs/main').read_bytes()
    text_off, text_base, text_len = struct.unpack_from('<III', nso, 16)
    terms = [b'advfont', b'font_Normal', b'sysfont', b'.ffu', b'Normal', b'/font/', b'font_%s', b'Shader_Font']
    references = []
    for file in [WORK / 'main.flat'] + list((WORK / 'source').rglob('*')):
        if not file.is_file() or file.suffix.lower() == '.ffu':
            continue
        raw = file.read_bytes()
        for term in terms:
            start = 0
            while (at := raw.find(term, start)) >= 0:
                lo = raw.rfind(b'\x00', max(0, at - 90), at) + 1
                hi = raw.find(b'\x00', at, min(len(raw), at + 160))
                if hi < 0:
                    hi = min(len(raw), at + 100)
                references.append({'file': str(file.relative_to(WORK)), 'offset': hex(at), 'string_start': hex(lo), 'term': term.decode('ascii'), 'context': raw[lo:hi].decode('utf-8', 'replace')})
                start = at + len(term)
    font_strings = [row for row in references if row['file'] == 'main.flat' and '.ffu' in row['context']]
    targets = {int(row['string_start'], 16): row['context'] for row in font_strings}
    disassembler = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    disassembler.skipdata = True
    instructions = list(disassembler.disasm_lite(flat[text_base:text_base + text_len], text_base))
    xrefs = []
    for i, ins in enumerate(instructions):
        address, _, mnemonic, operands = ins
        if mnemonic != 'adrp':
            continue
        parts = operands.split(', ')
        if len(parts) != 2 or not parts[1].startswith('#'):
            continue
        register, page = (parts[0], int(parts[1][1:], 0))
        for j in range(i + 1, min(i + 8, len(instructions))):
            a, _, m, op = instructions[j]
            fields = op.split(', ')
            if m == 'add' and len(fields) == 3 and (fields[1] == register) and fields[2].startswith('#'):
                target = page + int(fields[2][1:], 0)
                if target in targets:
                    xrefs.append({'target': hex(target), 'string': targets[target], 'at': hex(a), 'code': [f'{x[0]:08x}: {x[2]} {x[3]}' for x in instructions[max(0, i - 12):min(len(instructions), j + 24)]]})
                break
    fonts = []
    for path in sorted((WORK / 'original_fonts').glob('*.ffu')):
        font = read_font(path.read_bytes())
        chars = []
        for char in '少女王子物語夢愛希望，。！？「」……——abcAg012':
            key = int.from_bytes(char.encode('utf-8'), 'big')
            if key not in font['mapping']:
                continue
            image, glyph = decode(font, char)
            arr = np.asarray(image)
            white = (arr[:, :, 0] > 192) & (arr[:, :, 3] > 192)
            opaque = arr[:, :, 3] > 24
            coords = np.argwhere(opaque)
            bounds = [int(coords[:, 1].min()), int(coords[:, 0].min()), int(coords[:, 1].max() + 1), int(coords[:, 0].max() + 1)] if len(coords) else None
            chars.append({'char': char, 'cell': [glyph['width'], glyph['height']], 'extra_bytes': glyph['extra_bytes'], 'rgba_bounds_alpha25': bounds, 'opaque_pixels': int(opaque.sum()), 'white_pixels': int(white.sum())})
        fonts.append({'file': path.name, 'palette': font['palette'], 'footer_sha256': hashlib.sha256(font['footer']).hexdigest(), 'footer_bytes': len(font['footer']), 'samples': chars})
    result = {'references': references, 'font_xrefs': xrefs, 'fonts': fonts, 'runtime_tested': False, 'text_segment': {'address': text_base, 'bytes': text_len, 'decoded_entries': len(instructions)}}
    (WORK / 'preview_source_analysis.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'references': references, 'font_xrefs': xrefs, 'font_summary': [{**f, 'samples': f['samples'][:3]} for f in fonts]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
