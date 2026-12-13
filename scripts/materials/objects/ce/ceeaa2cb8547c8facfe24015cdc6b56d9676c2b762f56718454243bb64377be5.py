"""Bake approved faces, preserving native symbols and verifying written PNG cells."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import defaultdict
import io
import json
import struct
from fontTools.ttLib import TTFont
from PIL import Image
from PIL.PngImagePlugin import PngInfo
from project import *
from inspect_fonts import adapter
from preview_raster import CONFIG, raster

def prepare_encoding():
    native = (WORK / 'original/main.flat').read_bytes()
    base = load(WORK / 'baseline_aliases.json')
    encoding = {c: bytes.fromhex(code) for c, code in base['encoding'].items()}
    required = set(encoding)
    for row in load(WORK / 'supplement-native-frozen.json') + load(WORK / 'supplement-script-frozen.json'):
        required.update((c for c in row['translation'] if not c.isascii() and (not 983040 <= ord(c) <= 983295)))
    _, _, lookup = adapter.glyph_mapping(native)
    used = set((lookup(int.from_bytes(code, 'big')) for code in encoding.values()))
    original_rows = adapter.read_unicode_table((WORK / 'original/fonts/UNICODE_SJIS.bin').read_bytes())
    unicode_codes = defaultdict(list)
    for c, code in original_rows:
        unicode_codes[c].append(code)
    original_chars = set()
    with (WORK / 'source-text-fields.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            original_chars.update(json.loads(line)['source'])
    for row in load(WORK / 'native-string-candidates.json'):
        original_chars.update(row['source'])
    for c in original_chars:
        codes = unicode_codes.get(c, [])
        if not codes:
            try:
                codes = [c.encode('cp932')]
            except UnicodeEncodeError:
                continue
        for code in codes:
            index = lookup(int.from_bytes(code, 'big'))
            if index is not None:
                used.add(index)
    candidates = {}
    for lead in range(129, 235):
        for trail in range(64, 253):
            code = bytes((lead, trail))
            index = lookup(int.from_bytes(code, 'big'))
            if index is None or index in used or index in candidates:
                continue
            try:
                source = code.decode('cp932')
            except UnicodeDecodeError:
                continue
            if len(source) == 1:
                candidates[index] = code
    additions = sorted(required - set(encoding))
    assert len(additions) <= len(candidates), (len(additions), len(candidates))
    pua = {c: p for p, c in base['pua'].items()}
    table = (WORK / 'baseline/fonts/UNICODE_SJIS.bin').read_bytes()
    for number, (c, index) in enumerate(zip(additions, sorted(candidates, reverse=True)), len(encoding)):
        code = candidates[index]
        assert index not in used and 0 <= index < 7168
        encoding[c] = code
        p = chr(57344 + number)
        assert p not in unicode_codes and number < 6400
        pua[c] = p
        table += p.encode('utf-8') + b'\x00' + code + b'\x00'
    assignments = {c: {'code': code.hex(), 'index': lookup(int.from_bytes(code, 'big')), 'pua': pua[c]} for c, code in encoding.items()}
    assert len({r['index'] for r in assignments.values()}) == len(assignments)
    save(WORK / 'final-encoding.json', assignments)
    save(REPORT / '字库编码分配核验.json', {'baseline_aliases': len(base['encoding']), 'new_aliases': len(additions), 'total_aliases': len(assignments), 'available_safe_new_cells': len(candidates), 'new_cells_disjoint_from_all_source_script_and_native_candidates': True, 'native_lookup_capacity': 7168, 'all_indices_unique': True, 'runtime_tested': False})
    return (assignments, table)

def main():
    approved = load(WORK / 'approved-fonts.json')
    assert approved['approval'].startswith('user approved')
    assignments, table = prepare_encoding()
    _, _, lookup = adapter.glyph_mapping((WORK / 'original/main.flat').read_bytes())
    output = WORK / 'built/fonts'
    assert not output.exists(), 'Preserve earlier full font candidates'
    output.mkdir(parents=True)
    symbol_aliases = {'·': '・', '—': '―'}
    records = {}
    for parameters, sample in zip(CONFIG, approved['records'], strict=True):
        name = parameters['resource']
        assert parameters == sample['parameters']
        assert file_sha(parameters['font']) == sample['font_sha256']
        source_path = WORK / 'original/fonts' / (name + '.bin')
        png = Image.open(source_path)
        original = png.convert('RGBA')
        image = original.copy()
        with TTFont(parameters['font']) as face:
            cmap = face.getBestCmap()
        changed = {}
        symbols = []
        missing, blank, clipped = ([], [], [])
        for c, assignment in assignments.items():
            is_han = 13312 <= ord(c) <= 40959 or 63744 <= ord(c) <= 64255
            if is_han:
                if ord(c) not in cmap:
                    missing.append(c)
                    continue
                tile, metrics = raster(c, parameters)
                if metrics['outside_cell']:
                    clipped.append({'character': c, 'metrics': metrics})
                if not tile.getchannel('A').getbbox():
                    blank.append(c)
            else:
                donor = symbol_aliases.get(c, c)
                code = donor.encode('cp932')
                source_index = lookup(int.from_bytes(code, 'big'))
                assert source_index is not None, (name, c, donor)
                tile = original.crop(adapter.cell_box(source_index))
                assert tile.getchannel('A').getbbox() or c == '\u3000', (name, c)
                symbols.append({'character': c, 'native_donor': donor, 'index': source_index, 'sha256': digest(tile.tobytes())})
            image.paste(tile, adapter.cell_box(assignment['index']))
            changed[assignment['index']] = {'character': c, 'rgba_sha256': digest(tile.tobytes()), 'kind': 'Chinese alias'}
        assert not missing and (not blank) and (not clipped), (name, missing, blank, clipped[:5])
        for item in sample['records']:
            c = item['character']
            tile = image.crop(adapter.cell_box(assignments[c]['index']))
            assert digest(tile.tobytes()) == item['candidate_rgba_sha256'], (name, c)
            assert item['index'] not in changed or changed[item['index']]['character'] == c
            image.paste(tile, tuple(item['cell_box']))
            changed[item['index']] = {'character': c, 'rgba_sha256': digest(tile.tobytes()), 'kind': 'approved sample'}
        info = PngInfo()
        if 'gamma' in png.info:
            info.add(b'gAMA', struct.pack('>I', round(png.info['gamma'] * 100000)))
        if 'Software' in png.info:
            info.add_text('Software', png.info['Software'])
        path = output / (name + '.bin')
        image.save(path, format='PNG', pnginfo=info, compress_level=9)
        decoded = Image.open(path).convert('RGBA')
        inverse = decoded.copy()
        for index, cell in changed.items():
            box = adapter.cell_box(index)
            assert digest(decoded.crop(box).tobytes()) == cell['rgba_sha256']
            inverse.paste(original.crop(box), box)
        assert inverse.tobytes() == original.tobytes()
        records[name] = {'parameters': parameters, 'sha256': file_sha(path), 'cells': changed, 'retained_native_symbols': symbols, 'required_characters': len(assignments), 'missing': missing, 'blank': blank, 'clipped': clipped, 'outside_changed_cells_pixels_unchanged': True, 'approved_samples_in_native_and_alias_cells': True}
        save(WORK / 'font-build-records.json', records)
        progress(f'{name}完整字库已重新栅格化并回读：{len(assignments)}个用字编码均有实际字形；缺字、空字和裁切均为0，十字样本与确认预览一致。')
    entries, _ = adapter.read_index(WORK / 'original/romfs/FONTDATA.BIN')
    for entry in entries:
        name = entry['name']
        if name not in records:
            (output / (name + '.bin')).write_bytes(table if name == 'UNICODE_SJIS' else (WORK / 'original/fonts' / (name + '.bin')).read_bytes())
    save(REPORT / '完整字库制作核验.json', {'faces': {name: {k: v for k, v in row.items() if k != 'cells'} for name, row in records.items()}, 'sample': approved['sample'], 'preview_approval': approved['approval'], 'runtime_tested': False})
    print('font bake/readback passed', len(assignments))
if __name__ == '__main__':
    main()
