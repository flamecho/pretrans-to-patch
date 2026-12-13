"""Restore original proportional advances where all final ink fits; keep approvals exact."""
from pathlib import Path
import sys
import json
import struct
import hashlib
import math
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from PIL import Image
import yamiiro_cz_font as cz
from build_font_preview import FACES, SAMPLE
from yamiiro_repack_proof import repack

def sha(data):
    return hashlib.sha256(data).hexdigest()

def normalize(size):
    folder = WORK / f'fonts_ready/size{size}'
    proof = json.loads((folder / 'proof.json').read_text('utf-8'))
    if proof.get('proportional_revision') == 1:
        return proof
    raw = (folder / f'info{size}').read_bytes()
    nominal, cell, count, shape, draw, indexes, metrics = cz.read_info(raw)
    old = cz.read_info(cz.member(WORK / 'resources/font_switch_1920/FONT__INFO.PAK', f'info{size}'))
    images = {}
    approved = json.loads((WORK / 'font_preview_v2/font_preview_manifest.json').read_text('utf-8'))
    for face in FACES:
        payload = (folder / f'{face}.cz2').read_bytes()
        prefix, image, chunks = cz.read_cz(payload)
        alpha = list(prefix[-1021::4])
        if size in (24, 48):
            entry = next((r for r in approved['native_samples'] if r['size'] == size and r['face'] == face))
            _, preview, _ = cz.read_cz(Path(entry['sample_path']).read_bytes())
            old_cell = size + 1
            for record in entry['candidate_records']:
                i = indexes[ord(record['char'])]
                x, y = (i % 100 * cell, i // 100 * cell)
                original_tile = preview.crop((i % 100 * old_cell, i // 100 * old_cell, i % 100 * old_cell + old_cell, i // 100 * old_cell + old_cell))
                image.paste(0, (x, y, x + cell, y + cell))
                image.paste(original_tile, (x, y))
                actual = image.crop((x + 1, y + 1, x + 1 + size, y + 1 + size)).point(alpha)
                assert sha(actual.tobytes()) == record['alpha_sha256']
            cooked = cz.write_cz(prefix, image, chunks)
            assert cz.read_cz(cooked)[1].tobytes() == image.tobytes()
            (folder / f'{face}.cz2').write_bytes(cooked)
        images[face] = (image, alpha)
    changes = []
    for char, geometry in proof['geometry'].items():
        if '㐀' <= char <= '鿿' or char in SAMPLE:
            continue
        index = indexes[ord(char)]
        original_index = old[5][ord(char)]
        if not original_index:
            continue
        original_advance = old[4][original_index * 3 + 1] or size
        right = 1
        x, y = (index % 100 * cell + 1, index // 100 * cell + 1)
        for image, alpha in images.values():
            bbox = image.crop((x, y, x + cell - 1, y + cell - 1)).point(alpha).getbbox()
            if bbox:
                right = max(right, bbox[2])
        advance = max(original_advance, right)
        assert advance < min(128, cell)
        previous = draw[index * 3 + 1]
        draw[index * 3 + 1] = advance
        metrics[ord(char) * 2 + 1] = advance
        geometry['advance'] = advance
        if previous != advance:
            changes.append({'char': char, 'before': previous, 'after': advance, 'original_advance': original_advance, 'actual_ink_right': right})
    proof['geometry'][' '] = {'advance': math.floor(size * 3 / 7), 'dy': 0, 'native_space_branch': '0x866b4, Japanese/Chinese locale'}
    proof['geometry']['\u3000'] = {'advance': size, 'dy': 0, 'native_space': True}
    proof['proportional_revision'] = 1
    proof['proportional_changes'] = changes
    info = raw[:shape] + bytes(draw) + struct.pack('<65536H', *indexes) + bytes(metrics)
    assert cz.read_info(info)[5] == indexes
    (folder / f'info{size}').write_bytes(info)
    (folder / 'proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print('NATIVE PROPORTIONAL METRICS', size, len(changes), flush=True)
    return proof
if __name__ == '__main__':
    cz.load_codec(WORK / 'cz2_codec.dll')
    sizes = [int(sys.argv[1])] if len(sys.argv) > 1 else [16, 24, 37, 38, 40, 42, 44, 46, 48, 49, 50, 52, 56]
    results = [normalize(s) for s in sizes]
    if len(sys.argv) > 1:
        sys.exit(0)
    replacements = {f'FONT_{face}.PAK': {} for face in FACES}
    replacements['FONT__INFO.PAK'] = {}
    for result in results:
        size = result['size']
        folder = WORK / f'fonts_ready/size{size}'
        replacements['FONT__INFO.PAK'][f'info{size}'] = (folder / f'info{size}').read_bytes()
        for face in FACES:
            replacements[f'FONT_{face}.PAK'][result['members'][face]] = (folder / f'{face}.cz2').read_bytes()
    hashes = {}
    for filename, changes in replacements.items():
        data = repack((WORK / 'resources/font_switch_1920' / filename).read_bytes(), changes)
        (WORK / 'fonts_ready' / filename).write_bytes(data)
        hashes[filename] = sha(data)
    proof = json.loads((WORK / 'fonts_ready/proof.json').read_text('utf-8'))
    proof.update({'sizes': results, 'pak_sha256': hashes, 'proportional_revision': 1, 'approved_samples_exact': True, 'approved_samples_extra_area_transparent': True})
    (WORK / 'fonts_ready/proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print('FONT METRICS AND SAMPLES FINALIZED', flush=True)
