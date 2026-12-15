"""Read original FFUs and donor metadata; draw original bitmap samples."""
import _ptp_source_config_2e42e111e8 as _ptp_config
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
import zipfile
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
sys.path.insert(0, _ptp_config.value('input_66bd211cfc'))
from bws_ffu_font import read_uf, write_uf
SAMPLE = '天地日月山川花草春秋'
DATABASE = Path(_ptp_config.value('input_fd2f50cb7b'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def decode_native(blob, character, scheme):
    endian = {b'UF': '<', b'FU': '>'}[blob[:2]]
    count, = struct.unpack_from(endian + 'H', blob, 2)
    end, ranges, table, pixels = struct.unpack_from(endian + '4I', blob, 16)
    code = int.from_bytes(character.encode(scheme), 'big')
    matches = []
    for i in range(count):
        first, stop, index = struct.unpack_from(endian + '3I', blob, ranges + i * 12)
        if first <= code < stop:
            matches.append(index + code - first)
    assert len(matches) == 1, (character, scheme)
    index = matches[0]
    width, height, length, offset = struct.unpack_from(endian + 'BBHI', blob, table + index * 8)
    data = blob[pixels + offset:pixels + offset + length]
    stride = (width + 7) // 8 * 8
    assert length == stride * height // 2
    palette = blob[32:ranges]
    colors = [(255, 255, 255, i * 17) for i in range(16)]
    if palette:
        assert len(palette) == 1032
        colors = [(palette[8 + i * 4 + 2], palette[8 + i * 4 + 1], palette[8 + i * 4], palette[8 + i * 4 + 3]) for i in range(16)]
    image = Image.new('RGBA', (width, height))
    image.putdata([colors[data[(y * stride + x) // 2] >> (4 if x % 2 == 0 else 0) & 15] for y in range(height) for x in range(width)])
    return (image, {'index': index, 'width': width, 'height': height, 'record_sha256': sha(struct.pack('<BB', width, height) + data), 'pixel_sha256': sha(image.tobytes())})

def main():
    reports = WORK / 'reports'
    reports.mkdir(exist_ok=True)
    fonts = []
    panel = Image.new('RGB', (1280, 900), '#252936')
    draw = ImageDraw.Draw(panel)
    label = ImageFont.truetype(_ptp_config.value('input_76f2471acf'), 23)
    draw.text((30, 20), '戦場の円舞曲：原始游戏字库直接解码（非运行截图）', font=label, fill='white')
    y = 80
    for path in sorted((WORK / 'original_members/SYSTEM').rglob('*.ffu')):
        blob = path.read_bytes()
        font = read_uf(blob)
        assert write_uf(font) == blob
        schemes = [scheme for scheme in ('cp932', 'utf-8') if all((int.from_bytes(c.encode(scheme), 'big') in font.mapping for c in SAMPLE))]
        assert len(schemes) == 1, (path.name, schemes)
        scheme = schemes[0]
        row = {'member': path.relative_to(WORK / 'original_members/SYSTEM').as_posix(), 'bytes': len(blob), 'sha256': sha(blob), 'glyphs': len(font.glyphs), 'ranges': struct.unpack_from('<H', blob, 2)[0], 'scheme': scheme, 'dimensions': {f'{w}x{h}': n for (w, h), n in __import__('collections').Counter(((w, h) for w, h, _ in font.glyphs)).items()}, 'palette': [list(blob[40 + i * 4:44 + i * 4]) for i in range(16)] if font.prefix else None, 'sample': {}}
        draw.text((30, y), f'{path.name} | {scheme} | {len(font.glyphs)} glyphs', font=label, fill='white')
        x = 35
        for character in SAMPLE:
            image, record = decode_native(blob, character, scheme)
            row['sample'][character] = record
            panel.paste(image, (x, y + 38), image)
            x += image.width
        fonts.append(row)
        y += 230
    panel.crop((0, 0, 1280, y + 20)).save(WORK / 'previews/original_font_inventory.png')
    (reports / 'original_fonts.json').write_text(json.dumps(fonts, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with zipfile.ZipFile(DATABASE) as archive:
        members = [{'name': item.filename, 'bytes': item.file_size, 'crc32': f'{item.CRC:08x}', 'encrypted': bool(item.flag_bits & 1)} for item in archive.infolist()]
        database_member, = [item for item in archive.infolist() if item.filename.endswith('.sqlite')]
        payload = archive.read(database_member, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
        documents = {item.filename: archive.read(item, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None).decode('utf-8-sig', errors='replace')[:12000] for item in archive.infolist() if item.filename.lower().endswith(('.txt', '.md', '.json')) and item.file_size < 100000}
    with sqlite3.connect(':memory:') as db:
        db.deserialize(payload)
        tables = [row[0] for row in db.execute("select name from sqlite_master where type='table'")]
        columns = db.execute('pragma table_info(artificialtrans)').fetchall()
        count = 0
        missing = 0
        translated_characters = set()
        for source, body in db.execute('select source, machineTrans from artificialtrans'):
            count += 1
            text = json.loads(body or '{}').get('rengong')
            if isinstance(text, str) and text.strip():
                translated_characters.update(text)
            else:
                missing += 1
    donor = {'archive': str(DATABASE), 'archive_sha256': sha(DATABASE.read_bytes()), 'members': members, 'documents': documents, 'tables': tables, 'columns': columns, 'rows': count, 'rows_without_rengong': missing, 'rengong_is_not_proof_of_human_proofreading': True, 'translated_character_union': ''.join(sorted(translated_characters)), 'sqlite_sha256': sha(payload)}
    (reports / 'donor_intake.json').write_text(json.dumps(donor, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'fonts': [{key: row[key] for key in ('member', 'glyphs', 'scheme', 'dimensions')} for row in fonts], 'donor_rows': count, 'donor_without_rengong': missing, 'donor_documents': list(documents), 'original_preview': str(WORK / 'previews/original_font_inventory.png')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
