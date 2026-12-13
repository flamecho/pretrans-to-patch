"""Build complete native FNTs with byte-proven approved raster parameters."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import json
import re
from hyakki_intake import REPORT, WORK, progress, save_json, sha256
import hyakki_font_preview as codec
import hyakki_font_preview_v2 as approved
OUTPUT = WORK / 'build' / 'font_members'

def padded_raster(font_path, character, size, baseline, advance):
    """Keep the preview's pixel math; give tall accented glyphs top padding."""
    from PIL import Image, ImageDraw, ImageFont
    supersampling = 8
    font = ImageFont.truetype(str(font_path), size * supersampling)
    span = max(size * 4, 80)
    origin_x = size
    padding_y = size * 2
    mask = Image.new('L', (span * supersampling, (span + padding_y) * supersampling))
    painter = ImageDraw.Draw(mask)
    painter.text((origin_x * supersampling, (baseline + padding_y) * supersampling), character, font=font, fill=255, anchor='ls', stroke_width=0)
    native = mask.resize((span, span + padding_y), Image.Resampling.LANCZOS)
    quantized = native.point(lambda value: min(15, (value + 8) // 17) * 17)
    bounds = quantized.getbbox()
    assert bounds is not None, (font_path.name, character, size, 'blank outline')
    left, top, right, bottom = bounds
    assert left > 0 and top > 0 and (right < span) and (bottom < span + padding_y), (font_path.name, character, size, bounds)
    cropped = quantized.crop(bounds)
    pixels = list(cropped.get_flattened_data())
    payload = bytes((pixels[i] // 17 << 4 | (pixels[i + 1] // 17 if i + 1 < len(pixels) else 0) for i in range(0, len(pixels), 2)))
    return {'cp': ord(character), 'advance': advance, 'width': cropped.width, 'height': cropped.height, 'left': left - origin_x, 'top': top - padding_y, 'payload': payload}

def complete_raster(font_path, character, size, baseline, advance):
    try:
        return codec.raster_glyph(font_path, character, size, baseline, advance)
    except AssertionError:
        return padded_raster(font_path, character, size, baseline, advance)

def same_glyph(a: dict, b: dict) -> bool:
    return all((a[key] == b[key] for key in ('cp', 'advance', 'width', 'height', 'left', 'top', 'payload')))

def build_one(metadata: dict, required: list[int], large_required: list[int]) -> dict:
    from fontTools.ttLib import TTFont
    from PIL import ImageFont
    name = metadata['name'].lower()
    path = OUTPUT / f"{metadata['id']:05d}" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    original = codec.read_fnt(__import__('pathlib').Path(metadata['path']).read_bytes())
    size = original['size']
    face = name[-5] if name[-5] in approved.FACES else 'a'
    vector = approved.SHARED / approved.FACES[face]['file']
    sample_paths = [REPORT / '字体预览_v2' / folder / name for folder in ('native_samples', 'native_punctuation_samples')]
    samples = [codec.read_fnt(sample.read_bytes()) for sample in sample_paths if sample.exists()]
    sample_glyphs = {}
    for sample in samples:
        for cp, glyph in sample['glyphs'].items():
            if cp in sample_glyphs:
                assert same_glyph(glyph, sample_glyphs[cp])
            sample_glyphs[cp] = glyph
    baseline = (29 if face in 'ac' else 30) if size == 28 else original['glyphs'][ord('H')]['top'] + original['glyphs'][ord('H')]['height']
    points = set(original['glyphs']) | set(large_required if size == 28 else required) | set(sample_glyphs)
    proof_path = path.with_suffix('.proof.json')
    if path.exists() and proof_path.exists():
        record = json.loads(proof_path.read_text(encoding='utf-8'))
        blob = path.read_bytes()
        back = codec.read_fnt(blob)
        assert record['sha256'] == sha256(blob) and set(back['glyphs']) == points
        assert all((same_glyph(glyph, back['glyphs'][cp]) for cp, glyph in sample_glyphs.items()))
        print(f'{name}: reuse verified completed font', flush=True)
        return record
    ttf = TTFont(vector)
    cmap = ttf.getBestCmap()
    absent = [cp for cp in sorted(points) if cp not in cmap and (not chr(cp).isspace())]
    assert absent == ([8786] if face == 'b' and 8786 in points else [])
    ttf.close()
    original_truetype = ImageFont.truetype
    ImageFont.truetype = lru_cache(maxsize=16)(original_truetype)
    approved.ORIGINAL_RASTER = complete_raster
    glyphs = []
    retained = []
    for index, cp in enumerate(sorted(points)):
        source_glyph = original['glyphs'].get(cp)
        if chr(cp).isspace() or (cp == 8786 and face == 'b'):
            assert source_glyph is not None
            glyph = dict(source_glyph)
            retained.append({'codepoint': f'U+{cp:04X}', 'reason': 'Native whitespace metrics' if chr(cp).isspace() else 'Approved original symbol retained; absent from 975 Yuan cmap'})
        else:
            if cp in sample_glyphs:
                advance = sample_glyphs[cp]['advance']
            elif source_glyph is not None:
                advance = source_glyph['advance']
            elif cp == 183:
                advance = max(1, round(original_truetype(str(vector), size * 8).getlength(chr(cp)) / 8))
            else:
                advance = size
            glyph = approved.raster_with_native_punctuation(vector, chr(cp), size, baseline, advance)
        if cp in sample_glyphs:
            assert same_glyph(glyph, sample_glyphs[cp]), (name, chr(cp), 'approved glyph mismatch')
        glyphs.append(glyph)
        if index and index % 2000 == 0:
            print(f'{name}: {index}/{len(points)} glyphs', flush=True)
    blob = codec.write_fnt(size, glyphs)
    path.write_bytes(blob)
    back = codec.read_fnt(path.read_bytes())
    assert codec.write_fnt(size, list(back['glyphs'].values())) == blob
    for cp, glyph in sample_glyphs.items():
        assert same_glyph(glyph, back['glyphs'][cp])
    assert points == set(back['glyphs'])
    record = {'member_id': metadata['id'], 'file': name, 'path': str(path), 'face': face, 'size': size, 'family': approved.FACES[face]['family'], 'baseline': baseline, 'bytes': len(blob), 'glyphs': len(points), 'sha256': sha256(blob), 'source_bytes': metadata['size'], 'source_sha256': metadata['sha256'], 'approved_glyphs_exact': len(sample_glyphs), 'retained_original_glyphs': retained, 'bucket_max': max(back['buckets']), 'max_bitmap_offset': max((g['offset'] for g in back['glyphs'].values())), 'max_glyph_width': max((g['width'] for g in glyphs)), 'max_glyph_height': max((g['height'] for g in glyphs)), 'supersampling': 8, 'extra_bold': 0, 'baked_outline': 0, 'runtime_tested': False}
    save_json(path.with_suffix('.proof.json'), record)
    print(f'{name}: complete, {len(points)} glyphs, {len(blob)} bytes', flush=True)
    return record

def main():
    state = json.loads((REPORT / '当前阶段.json').read_text(encoding='utf-8'))
    assert state['font_approval_received'] and state['font_approved_version'] == 2
    required = sorted({ord(c) for c in (REPORT / 'final_required_characters.txt').read_text(encoding='utf-8')})
    rows = [json.loads(line) for line in (REPORT / 'translation_wording_prepared.jsonl').read_text(encoding='utf-8').splitlines()]
    large_text = ''.join((match for row in rows for match in re.findall('\\[f size="200"\\](.*?)\\[/f\\]', row['translation'], re.S)))
    large_required = sorted({ord(c) for c in large_text if not c.isspace()})
    members = [m for m in json.loads((REPORT / 'selected_members_by_id.json').read_text(encoding='utf-8')) if m['name'].lower().endswith('.fnt')]
    proofs = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(build_one, metadata, required, large_required) for metadata in members]
        for future in as_completed(futures):
            proofs.append(future.result())
            save_json(REPORT / 'complete_font_build_checkpoint.json', proofs)
            progress(f"完整字库构建{len(proofs)}/18完成；最新{proofs[-1]['file']}，已核对批准小样字形/位置/步进完全一致。")
    proofs.sort(key=lambda p: p['member_id'])
    save_json(REPORT / 'complete_font_build_proof.json', {'fonts': proofs, 'all_approved_samples_reproduced': True, 'required_nonspace_codepoints': len(required), 'runtime_tested': False})
if __name__ == '__main__':
    main()
