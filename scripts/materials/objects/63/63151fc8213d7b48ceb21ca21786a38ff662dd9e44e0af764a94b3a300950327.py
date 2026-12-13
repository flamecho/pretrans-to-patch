"""Bake the user-approved raster/metrics without changing character mappings."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import hashlib
import json
import math
import struct
import unicodedata
from intake import WORK, REPORT, record
from PIL import Image, ImageFont
from fontTools.ttLib import TTFont
from preview_font_revision_011 import revised_raster, assemble, FONT
from build_font import lzss
from build_resources import read_pack
from inspect_native import unpack_lzss
from native_font import read_gim, inspect_lfd
from make_font_preview import write_gim_pixels
BASE = WORK.parent
OUT = WORK / 'build/font_v1'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    assert not OUT.exists()
    OUT.mkdir(parents=True)
    preview = REPORT.parent / '字体预览/标点横画修订_v0.1.1_preview1/字库修订_预览与冻结.json'
    approval = json.loads(preview.read_text('utf-8'))
    base = (BASE / 'build/resources_v1/FONT.BIN').read_bytes()
    assert sha(base) == approval['baseline_font_sha256']
    source = {r['name']: base[r['offset']:r['offset'] + r['size']] for r in read_pack(base)}
    decoded = {n: unpack_lzss(d) for n, d in source.items()}
    current = inspect_lfd(decoded['MIDDLE.HFD'])
    original = inspect_lfd((BASE / 'decoded/font/MIDDLE.HFD').read_bytes())
    old_pages = [read_gim((BASE / f'decoded/font/MIDDLE_{i:02d}.GIM').read_bytes())[0] for i in range(original['pages'])]
    base_pages = [read_gim(decoded[f'MIDDLE_{i:02d}.GIM'])[0] for i in range(current['pages'])]
    template = decoded['MIDDLE_00.GIM']
    palette = read_gim(template)[1]['palette']
    mapping = json.loads((WORK / 'glyph_map.json').read_text('utf-8'))
    ledger = json.loads((WORK / 'translation_ledger.json').read_text('utf-8'))['records']
    native = json.loads((WORK / 'native_translation_ledger.json').read_text('utf-8'))
    needed = set(''.join((r['target_frozen'] for r in ledger)) + ''.join((r['target'] for r in native)))
    needed = {c for c in needed if ord(c) >= 128}
    cmap = TTFont(FONT).getBestCmap()
    assert all((ord(c) in cmap and c in mapping for c in needed))
    face = ImageFont.truetype(str(FONT), 128)
    canonical = json.loads((REPORT.parent / '完整字库静态核验_v1.json').read_text('utf-8'))['glyphs']
    approved = {r['glyph_id']: r for r in approval['sample_evidence']}
    pages, descriptors, evidence = ([], [], [])
    x, y, row_height = (128, 128, 0)
    retained = []
    for gid, entry in enumerate(canonical):
        before = current['records'][gid]
        char = approved.get(gid, {}).get('char', entry['char'])
        preserve = char is None or char.isspace() or entry['status'].startswith('unreferenced_')
        box, rule = (None, 'intentional_unused_native_or_blank_preserved')
        if not preserve:
            rendered, box, pad = revised_raster(char, face, palette)
            if not 0 <= box[1] < box[3] <= 20:
                assert char not in needed and gid not in approved, (char, box)
                preserve = True
                rule = 'unused_vertical_accent_preserved'
        if preserve:
            assert char not in needed or char.isspace(), (gid, char)
            glyph = base_pages[before[0]].crop(before[4:8]).getchannel('A')
            left, body, right = before[1:4]
            retained.append({'glyph_id': gid, 'char': char, 'reason': rule, 'sha256': sha(glyph.tobytes())})
        else:
            advance = sum(before[1:4])
            if 33 <= ord(char) <= 126:
                crop_x = min(0, box[0])
                advance = max(math.ceil(face.getlength(char) / 8), box[2])
                left, body, right = (crop_x, advance, -crop_x)
                rule = 'natural_latin_advance_and_bearing'
            elif unicodedata.category(char).startswith('P') or char in '…—－':
                crop_x = box[0]
                if gid < original['count']:
                    src = original['records'][gid]
                    src_box = old_pages[src[0]].crop(src[4:8]).getchannel('A').getbbox()
                    left = src[1] + (src_box[0] if src_box else 0)
                else:
                    left = box[0]
                left = min(left, max(0, advance - (box[2] - box[0])))
                body, right = (before[2], advance - left - before[2])
                rule = 'native_punctuation_ink_anchor_once'
            else:
                crop_x = min(0, box[0])
                left, body, right = before[1:4]
                rule = 'existing_han_advance_and_bearing'
            width, height = (max(1, box[2] - crop_x), max(16, box[3]))
            if rule == 'existing_han_advance_and_bearing':
                width = max(width, before[6] - before[4])
            glyph = rendered.crop((pad + crop_x, pad, pad + crop_x + width, pad + height))
            assert sum(glyph.tobytes()) == sum(rendered.tobytes()), (char, 'cropped ink')
        width, height = glyph.size
        assert width <= 32 and height <= 24
        if x + width > 128:
            x, y, row_height = (0, y + row_height + 1, 0)
        if y + height > 128:
            pages.append(Image.new('L', (128, 128)))
            x, y, row_height = (0, 0, 0)
        assert len(pages) <= 127
        pages[-1].paste(glyph, (x, y))
        desc = (len(pages) - 1, left, body, right, x, y, x + width, y + height)
        descriptors.append(desc)
        evidence.append({'glyph_id': gid, 'char': char, 'rule': rule, 'record': desc, 'alpha_sha256': sha(glyph.tobytes()), 'bbox': box, 'clipped_pixels': 0})
        if gid in approved:
            sample = approved[gid]
            assert sha(glyph.tobytes()) == sample['alpha_sha256'] and desc[1:4] == tuple(sample['new_record'][1:4]), char
            assert (width, height) == (sample['new_record'][6] - sample['new_record'][4], sample['new_record'][7] - sample['new_record'][5]), char
        x += width + 1
        row_height = max(row_height, height)
        if gid and gid % 1000 == 0:
            print('BAKED', gid, 'PAGES', len(pages), flush=True)
    hfd = bytearray(decoded['MIDDLE.HFD'][:current['names_start']])
    hfd[5] = len(pages)
    for i in range(len(pages)):
        hfd.extend(f'middle_{i:02d}'.encode('ascii').ljust(32, b'\x00'))
    for desc in descriptors:
        hfd.extend(struct.pack('<4b4h', *desc))
    members = {n: d for n, d in source.items() if n.startswith('SMALL')}
    members['MIDDLE.HFD'] = lzss(bytes(hfd))
    for i, page in enumerate(pages):
        members[f'MIDDLE_{i:02d}.GIM'] = lzss(write_gim_pixels(template, page))
    for n, data in members.items():
        (OUT / n).write_bytes(data)
    packed = assemble(members)
    (WORK / 'build/FONT.BIN').write_bytes(packed)
    decoded_back = {r['name']: unpack_lzss(packed[r['offset']:r['offset'] + r['size']]) for r in read_pack(packed)}
    face_back = inspect_lfd(decoded_back['MIDDLE.HFD'])
    atlas_back = [read_gim(decoded_back[f'MIDDLE_{i:02d}.GIM'])[0] for i in range(len(pages))]
    for e in evidence:
        desc = face_back['records'][e['glyph_id']]
        assert desc == tuple(e['record'])
        assert sha(atlas_back[desc[0]].crop(desc[4:8]).getchannel('A').tobytes()) == e['alpha_sha256']
    assert face_back['count'] == 4505 and decoded_back['MIDDLE.HFD'][12:current['names_start']] == decoded['MIDDLE.HFD'][12:current['names_start']]
    for c in needed:
        d = descriptors[mapping[c]['glyph_id']]
        assert c.isspace() or atlas_back[d[0]].crop(d[4:8]).getchannel('A').getbbox(), c
    advances = {c: sum(descriptors[m['glyph_id']][1:4]) for c, m in mapping.items()}
    advances[' '] = 8
    (WORK / 'revised_advances.json').write_text(json.dumps(advances, ensure_ascii=False, indent=2), 'utf-8')
    result = {'status': 'PASS_NATIVE_FULL_FONT', 'glyphs': 4505, 'pages': len(pages), 'members': len(members), 'size': len(packed), 'sha256': sha(packed), 'approved_sample_identity_count': len(approved), 'missing_referenced_glyphs': [], 'clipped_pixels': 0, 'mapping_identity': True, 'parameters': approval['parameters'], 'retained_exceptions': retained, 'evidence': evidence, 'runtime_tested': False}
    (REPORT / '完整修订字库核验.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    record(f'v0.1.1完整字库已烘焙并原生回读：4505字形/{len(pages)}页，{len(members)}成员/{len(packed)}字节，批准101样字像素/尺寸/度量完全一致；译文缺字与裁切均为0。继续原生字宽、排版和资源容量核验。')
    print({k: v for k, v in result.items() if k not in ('retained_exceptions', 'evidence')})
if __name__ == '__main__':
    main()
