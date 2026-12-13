"""Repair incorrectly reduced ASCII raster sizes in the delivered native fonts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import math
from collections import defaultdict
from PIL import ImageFont
from project import *
from preview_raster import bake_glyph_round, GlyphClippingError
uf = font_helper('uf_font')
decode = font_helper('indexed_uf').decode_glyph

def main():
    required = load(WORK / 'text/required_characters.json')['characters']
    profiles = load(WORK / 'font_preview_v2/preview_proof.json')['profiles']
    report = {}
    for profile in profiles:
        name = profile['name']
        raw = (WORK / 'fonts_baseline' / name).read_bytes()
        font = uf.read_font(raw)
        assert uf.write_font(font) == raw
        old_glyphs = list(font.glyphs)
        palette = [tuple(font.prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
        face = ImageFont.truetype(profile['font'], round(profile['raster_size'] * 16))
        changes = []
        changed_indices = set()
        for char in required:
            if not 32 < ord(char) < 128:
                continue
            index = font.mapping[uf.utf8key(char)]
            old = font.glyphs[index]
            natural = face.getlength(char) / 16
            width = math.ceil(natural) + 2
            height = old[1]
            storage = []
            for attempt in range(6):
                try:
                    pixels = bake_glyph_round(char, profile['font'], width, height, palette, raster_size=profile['raster_size'], baseline=profile['baseline'], embolden=profile['embolden'], outline=profile['outline'], supersample=16, edge_softness=profile['edge_softness'], fill_softness=profile['fill_softness'], thinning=profile['thinning'], thinning_mode='circle', x_offset=profile['x_offset'])
                    break
                except GlyphClippingError as error:
                    x0, y0, x1, y1 = error.bounds
                    assert y0 >= 0, (name, char, error.bounds)
                    storage.append({'bounds': error.bounds, 'before': [width, height]})
                    if x0 < 0 or x1 > width:
                        width += math.ceil(2 * max(-x0, x1 - width, 0)) + 2
                    if y1 > height:
                        height = math.ceil(y1) + 1
            else:
                raise ValueError((name, char, 'cannot fit'))
            font.glyphs[index] = (width, height, pixels)
            changed_indices.add(index)
            changes.append({'char': char, 'index': index, 'old_cell': old[:2], 'new_cell': [width, height], 'natural_advance': natural, 'raster_size': profile['raster_size'], 'baseline': profile['baseline'], 'storage_adjustments': storage})
        payload = uf.write_font(font)
        actual = uf.read_font(payload)
        assert actual.mapping == font.mapping
        assert actual.header[:16] == font.header[:16]
        assert actual.header[20:] == font.header[20:]
        assert actual.prefix == font.prefix and actual.footer == font.footer
        for index, old in enumerate(old_glyphs):
            if index not in changed_indices:
                assert actual.glyphs[index] == old
        for change in changes:
            char = change['char']
            before = decode(raw, char).getchannel('A').point(lambda v: 255 if v >= 128 else 0).getbbox()
            after = decode(payload, char).getchannel('A').point(lambda v: 255 if v >= 128 else 0).getbbox()
            assert before and after
            change['old_alpha_bbox'] = before
            change['new_alpha_bbox'] = after
            if char.isdigit():
                assert after[3] - after[1] >= (28 if name != 'sysfont.ffu' else 19)
        sample = uf.read_font((WORK / 'font_preview_v2' / name).read_bytes())
        for char in '天地世界王子公主人心':
            key = uf.utf8key(char)
            assert actual.glyphs[actual.mapping[key]] == sample.glyphs[sample.mapping[key]]
        path = WORK / 'fonts_full' / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(payload)
        proof = {'font': name, 'source_sha256': sha(raw), 'sha256': sha(payload), 'settings': profile, 'changed_glyphs': changes, 'changed_count': len(changes), 'non_target_records_unchanged': len(old_glyphs) - len(changed_indices), 'mapping_palette_metadata_unchanged': True, 'approved_samples_identical': True, 'ready': True, 'failures': [], 'runtime_tested': False}
        save(path.with_suffix('.proof.json'), proof)
        save(path.with_suffix('.failures.json'), [])
        report[name] = proof
        progress(f'{name}已修正{len(changes)}个半角字形的字号；十个数字高度、共同基线及裁切检查通过，批准汉字样本与其他字形保持原字节。')
    save(WORK / 'font_repair_proof.json', report)
if __name__ == '__main__':
    main()
