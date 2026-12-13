"""Create a compact, verified v1.1.1 font candidate within the native CZ2 limit."""
from pathlib import Path
import sys
import json
import math
import struct
import hashlib
import shutil
WORK = Path(__file__).resolve().parents[1]
REPAIR = Path(__file__).resolve().parent
SOURCE_STAGE = WORK / 'release_stage'
STAGE = REPAIR / 'release_stage_v1_1_1'
TITLE = '010024F024250000'
SIZES = (48, 49, 50, 52)
COMPACT_CELL = 80
CHUNK_LIMIT = 220000
FACES = ('GOTHIC1', 'GOTHIC2', 'GOTHIC3', 'MINCHO', 'MODERN')
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
import yamiiro_cz_font as cz
from yamiiro_repack_proof import repack

def sha(data):
    return hashlib.sha256(data).hexdigest()

def member(blob, name):
    directory = cz.pak(blob)
    start, amount = directory['entries'][directory['names'].index(name)]
    return blob[start:start + amount]

def update_info(info_blob):
    directory = cz.pak(info_blob)
    replacements = {}
    for size in SIZES:
        name = next((n for n in directory['names'] if n.endswith(str(size))))
        payload = bytearray(member(info_blob, name))
        nominal, old_cell = struct.unpack_from('<HH', payload)
        count = cz.read_info(bytes(payload))[2]
        assert nominal == size and old_cell > COMPACT_CELL and (count == 8241)
        struct.pack_into('<H', payload, 2, COMPACT_CELL)
        assert cz.read_info(bytes(payload))[1] == COMPACT_CELL
        replacements[name] = bytes(payload)
    return repack(info_blob, replacements)

def compact_atlas(payload, expected_cell, count):
    prefix, image, old_chunks = cz.read_cz(payload)
    assert image.width == 100 * expected_cell
    rows = math.ceil(count / 100)
    assert image.height >= rows * expected_cell
    assert not image.crop((0, rows * expected_cell, image.width, image.height)).getbbox()
    compact = cz.Image.new('L', (100 * COMPACT_CELL, rows * COMPACT_CELL + 2))
    for index in range(count):
        x = index % 100 * expected_cell
        y = index // 100 * expected_cell
        tile = image.crop((x, y, x + expected_cell, y + expected_cell))
        assert not tile.crop((COMPACT_CELL, 0, expected_cell, expected_cell)).getbbox(), ('horizontal ink would be clipped', index, expected_cell)
        assert not tile.crop((0, COMPACT_CELL, expected_cell, expected_cell)).getbbox(), ('vertical ink would be clipped', index, expected_cell)
        compact.paste(tile.crop((0, 0, COMPACT_CELL, COMPACT_CELL)), (index % 100 * COMPACT_CELL, index // 100 * COMPACT_CELL))
    raw_size = compact.width * compact.height
    assert math.ceil(raw_size / CHUNK_LIMIT) <= 256, (image.size, compact.size, raw_size)
    rebuilt = cz.write_cz(prefix, compact, [raw_size])
    out_prefix, decoded, chunks = cz.read_cz(rebuilt)
    assert out_prefix[:8] == prefix[:8] and out_prefix[12:] == prefix[12:] and (decoded.tobytes() == compact.tobytes())
    assert max(chunks) <= CHUNK_LIMIT and len(chunks) <= 256
    result = {'before_dimensions': list(image.size), 'after_dimensions': list(compact.size), 'before_cell': expected_cell, 'after_cell': COMPACT_CELL, 'glyph_slots': count, 'before_chunks': len(old_chunks), 'after_chunks': len(chunks), 'max_decoded_chunk': max(chunks), 'atlas_sha256_before': sha(image.tobytes()), 'atlas_sha256_compacted': sha(compact.tobytes()), 'all_pixels_outside_compacted_cells_were_zero': True, 'roundtrip_exact': True}
    return (rebuilt, result)

def main():
    cz.load_codec(WORK / 'cz2_codec.dll')
    shutil.copytree(SOURCE_STAGE, STAGE, dirs_exist_ok=True)
    romfs = STAGE / f'atmosphere/contents/{TITLE}/romfs'
    font_root = romfs / 'font_switch_1920'
    info_name = 'FONT__INFO.PAK'
    (font_root / info_name).write_bytes(update_info((font_root / info_name).read_bytes()))
    proof = {'version': '1.1.1', 'compact_cell': COMPACT_CELL, 'chunk_limit': CHUNK_LIMIT, 'runtime_tested': False, 'atlases': {}}
    for face in FACES:
        filename = f'FONT_{face}.PAK'
        path = font_root / filename
        source = path.read_bytes()
        directory = cz.pak(source)
        replacements = {}
        for size in SIZES:
            name = next((n for n in directory['names'] if n.endswith(str(size))))
            info_data = member((font_root / info_name).read_bytes(), f'info{size}')
            nominal, cell = struct.unpack_from('<HH', info_data)
            count = cz.read_info(info_data)[2]
            assert nominal == size and cell == COMPACT_CELL
            before = member(source, name)
            after, detail = compact_atlas(before, expected_cell=next((old for old in (84, 86, 87, 91) if old == struct.unpack_from('<HH', before, 8)[0] // 100)), count=count)
            replacements[name] = after
            proof['atlases'][f'{filename}/{name}'] = detail
            print('COMPACTED', face, size, detail['before_chunks'], '->', detail['after_chunks'], flush=True)
        path.write_bytes(repack(source, replacements))
    proof_path = REPAIR / 'compact_atlas_proof.json'
    proof_path.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('COMPACT CANDIDATE READY', STAGE, 'atlases', len(proof['atlases']), 'max chunks', max((r['after_chunks'] for r in proof['atlases'].values())), flush=True)
if __name__ == '__main__':
    main()
