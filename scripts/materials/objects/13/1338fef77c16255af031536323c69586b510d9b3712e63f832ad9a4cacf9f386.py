"""Independently verify the final repair, native string references and original story."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import zipfile
from prepare_shini import archive
from audit_shini_translation import shini
from build_shini_patch import read_text
from shini_script_candidate import read_operands
from shini_font import Map, atlas, box, glyph, verify_native_cells
from shini_dictionary import BUILD_ID, apply_ips
from verify_shini_dictionary import Native, BASE, OUTPUT, ENCODE_INPUT, HEAP, verify as verify_dictionary
from PIL import ImageFont
from shini_font_layout import baseline_glyph, legacy_centered_glyph
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_352528c99b')
OUT = WORK / 'repair_v0.2.0'
VERSION = '0.2.0'
BASE_REPORT = WORK / 'repair_v0.2.0/report.json'
DISPLAY_EDITS = WORK / 'repair_v0.2.0/display_edits.json'
NATIVE_EDITS = WORK / 'repair_v0.2.0/native_display_edits.json'
PREFIX = 'atmosphere/contents/0100AFA01750C000/romfs/'
IPS_NAME = f'atmosphere/exefs_patches/Shini_zh_102/{BUILD_ID}.ips'

def unpack(index, data):
    rows, stream = archive.load(index, data)
    return {r['name']: archive.unpack_entry(stream, r) for r in rows}

def verify():
    package = WORK / f'死神と少女_简体中文修复候选_v{VERSION}_适用1.0.2.zip'
    report = json.loads(BASE_REPORT.read_text('utf-8'))
    assert not report['runtime_tested'] and report['update_version'] == 131072
    font = json.loads((OUT / 'font_summary.json').read_text('utf-8'))

    def expected_glyph(face, char, index):
        if 'baseline_layout' in font:
            return baseline_glyph(face, char, sample_width=30 if index < 256 else 60)
        return legacy_centered_glyph(face, char)
    reverse = {bytes.fromhex(r['code']): r['char'] for r in font['extension']}
    mapping = {c: bytes.fromhex(code) for c, code in font['text_encoding'].items()}
    edits = {(r['script'], r['source_offset'], r['operand']): r for r in json.loads(DISPLAY_EDITS.read_text('utf-8'))}
    if (OUT / 'fullscreen_edits.json').exists():
        for row in json.loads((OUT / 'fullscreen_edits.json').read_text('utf-8')):
            key = (row['script'], row['source_offset'], row['operand'])
            assert key not in edits
            edits[key] = row
    native_edits = json.loads(NATIVE_EDITS.read_text('utf-8'))
    counts = Counter()
    with zipfile.ZipFile(package) as z, tempfile.TemporaryDirectory(prefix='verify_v020_', dir=OUT) as temp:
        assert z.testzip() is None
        payload = {n: z.read(n) for n in z.namelist() if n.startswith('atmosphere/')}
        checks = {name: checksum for checksum, name in (line.split('  ', 1) for line in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert len(payload) == 5 and set(payload) == set(checks)
        assert all((hashlib.sha256(data).hexdigest() == checks[name] for name, data in payload.items()))
        for name in ('FONTDATA.BIN', 'FONTDATA.ARC', 'SCRDATA.BIN', 'SCRDATA.ARC'):
            (Path(temp) / name).write_bytes(payload[PREFIX + name])
        sources = unpack(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
        previous = unpack(WORK / 'script_candidate/SCRDATA.BIN', WORK / 'script_candidate/SCRDATA.ARC')
        scripts = unpack(Path(temp) / 'SCRDATA.BIN', Path(temp) / 'SCRDATA.ARC')
        assert list(sources) == list(scripts) == list(previous) and len(scripts) == 461
        for name, source in sources.items():
            a, error = shini.D.disasm(source)
            b, error = shini.D.disasm(previous[name])
            c, error = shini.D.disasm(scripts[name])
            assert not error and len(a) == len(b) == len(c)
            for original, prior, delivered in zip(a, b, c):
                pos, op, size, ident, _ = original
                ppos, pop, psize, pid, _ = prior
                npos, nop, nsize, nid, _ = delivered
                assert (op, ident) == (pop, pid) == (nop, nid)
                before = read_operands(previous[name], ppos, psize)
                actual = read_operands(scripts[name], npos, nsize)
                assert len(before) == len(actual)
                for index, (old, new) in enumerate(zip(before, actual)):
                    edit = edits.pop((name, pos, index), None)
                    if edit:
                        assert old[0] == new[0] == 3
                        expected = edit['translation']
                        assert read_text(new[1], reverse) == expected
                        if op == shini.OPT_OP:
                            assert old[1].rsplit(b',', 1)[1] == new[1].rsplit(b',', 1)[1]
                        counts['display_operands_checked'] += 1
                    else:
                        assert old == new, (name, ident, index)
                        if old[0] == 3:
                            counts['original_story_and_non_display_fields_preserved'] += 1
                counts['instructions_checked'] += 1
        assert not edits and counts['instructions_checked'] == 225567
        fonts = unpack(Path(temp) / 'FONTDATA.BIN', Path(temp) / 'FONTDATA.ARC')
        old_fonts = unpack(WORK / 'resources/FONTDATA.BIN', WORK / 'resources/FONTDATA.ARC')
        assert fonts['SOFKEY'] == old_fonts['SOFKEY']
        if 'ruby_font' not in font:
            assert fonts['RUBYFILE'] == old_fonts['RUBYFILE']
        else:
            from PIL import Image, ImageDraw
            ruby = fonts['RUBYFILE']
            assert ruby[:1042] == old_fonts['RUBYFILE'][:1042]
            palette = [ruby[18 + 4 * i + 3] for i in range(256)]
            lookup = [min(range(256), key=lambda i: (abs(palette[i] - v), i)) for v in range(256)]
            actual = Image.frombytes('L', (480, 480), ruby[1042:]).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            ruby_face = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), 28)
            for row in font['ruby_font']['mapping']:
                if font['ruby_font'].get('baseline_layout'):
                    tile = baseline_glyph(ruby_face, row['char'], cell=30, sample_width=30)
                else:
                    tile = legacy_centered_glyph(ruby_face, row['char'], cell=30)
                expected = bytes((lookup[v] for v in tile.tobytes()))
                index = row['index']
                crop = (index % 16 * 30, index // 16 * 30, (index % 16 + 1) * 30, (index // 16 + 1) * 30)
                assert actual.crop(crop).tobytes() == expected
                counts['ruby_wenkai_glyphs'] += 1
        assert hashlib.sha256(fonts['FONTMARU']).hexdigest() == font['font_sha256']
        assert hashlib.sha256(fonts['UNICODE_SJIS']).hexdigest() == font['unicode_sha256']
        image = atlas(fonts['FONTMARU'])
        reader = Map((WORK / 'main.flat').read_bytes())
        face = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), 55)
        for index, char in font.get('all_wenkai_cells', {}).items():
            assert image.crop(box(int(index))).tobytes() == expected_glyph(face, char, int(index)).tobytes()
            counts['all_wenkai_glyph_pixels'] += 1
        for row in font['extension']:
            assert reader.index(int(row['code'], 16)) == row['glyph']
            assert image.crop(box(row['glyph'])).tobytes() == expected_glyph(face, row['char'], row['glyph']).tobytes()
            counts['extended_glyph_pixels'] += 1
        patch = payload[IPS_NAME]
        if 'all_wenkai_cells' in font:
            stem = Path(IPS_NAME).stem
            query = (WORK / 'main').read_bytes()[64:96].hex().upper().rstrip('0')
            assert stem.ljust(64, '0') == query.ljust(64, '0')
            counts['eden_case_sensitive_ips_name_checks'] = 1
            legacy = reader.index(int.from_bytes('紗'.encode('cp932'), 'big'))
            assert font['all_wenkai_cells'][str(legacy)] == '纱'
            assert image.crop(box(legacy)).tobytes() == expected_glyph(face, '纱', legacy).tobytes()
            counts['legacy_default_simplified_wenkai_checks'] = 1
        patched = apply_ips((WORK / 'main.flat').read_bytes(), patch)
        machine = Native(patched)
        table_address = HEAP + 143360
        machine.emu.mem_write(table_address, fonts['UNICODE_SJIS'])
        machine.put(BASE + 79270444, table_address)
        machine.put(BASE + 79270448, len(fonts['UNICODE_SJIS']))
        for row in native_edits:
            target = row['delivered_offset']
            actual = patched[target:patched.index(0, target)].decode('utf-8')
            assert actual == row['translation']
            for ref in row['consumer_references']:
                field = ref['field']
                if ref['kind'] == 'reloc':
                    actual_pointer = machine.get(BASE + field)
                else:
                    actual_pointer = BASE + ref['reader'] + 8 + machine.get(BASE + field) & 4294967295
                assert actual_pointer == BASE + target
                assert machine.cstring(actual_pointer).decode('utf-8') == actual
                counts['native_display_references_checked'] += 1
            machine.emu.mem_write(ENCODE_INPUT, actual.encode('utf-8') + b'\x00')
            status, encoded = machine.call(350768, [OUTPUT, ENCODE_INPUT], count=20000000)
            assert status == 0 and read_text(encoded, reverse) == actual
            counts['native_system_encoding_checks'] += 1
        for row in font['extension'][-font['counts']['new_display_aliases']:]:
            machine.emu.mem_write(ENCODE_INPUT, row['char'].encode('utf-8') + b'\x00')
            status, encoded = machine.call(350768, [OUTPUT, ENCODE_INPUT], count=2000000)
            assert status == 0 and encoded == bytes.fromhex(row['code'])
        counts.update(verify_dictionary(WORK, patch))
        counts['native_glyph_index_cases'] = verify_native_cells((WORK / 'main.flat').read_bytes())
    summary = {'archive': str(package), 'archive_sha256': hashlib.sha256(package.read_bytes()).hexdigest(), 'archive_bytes': package.stat().st_size, 'runtime_tested': False, 'counts': dict(counts), 'old_story_semantic_markers_and_commands_preserved': True, 'puzzle_keys_preserved': True, 'keyboard_icon_preserved': True, 'ruby_font_updated': 'ruby_font' in font}
    (OUT / 'independent_verification.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    verify()
