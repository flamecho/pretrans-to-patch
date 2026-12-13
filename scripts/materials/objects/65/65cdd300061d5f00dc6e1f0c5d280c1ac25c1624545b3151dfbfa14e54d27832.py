"""Verify the delivered glossary repair and preserve the v0.2.0 payload semantics."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import zipfile
from PIL import ImageFont
from bws_ffu_font import read_uf, utf8key, glyph
from bws_glossary import read, rewrite
from bws_glossary_native import verify as verify_native
from build_bws_glossary_repair import OUT, PREVIOUS, measure, AVAILABLE
from build_bws_repair import ROOT, FONT, TID, sha, checkpoint, native_font_proof
from prepare_bws_translation import CPK
from verify_bws_repair import native_advance

def main():
    summary = json.loads((OUT / 'build_summary.json').read_text('utf-8'))
    previous = json.loads((PREVIOUS / 'build_summary.json').read_text('utf-8'))
    archive_path = Path(summary['archive'])
    assert sha(archive_path.read_bytes()) == summary['archive_sha256']
    independent = OUT / 'independent'
    independent.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive_path) as archive, zipfile.ZipFile(Path(previous['archive'])) as before:
        assert archive.testzip() is None
        assert len({n.casefold() for n in archive.namelist()}) == len(archive.namelist())
        checks = dict(((name, digest) for digest, name in (line.split('  ', 1) for line in archive.read('SHA256SUMS.txt').decode('ascii').splitlines())))
        assert len(checks) == 2
        for name, digest in checks.items():
            payload = archive.read(name)
            assert sha(payload) == digest
            (independent / Path(name).name).write_bytes(payload)
        assert archive.read('补译清单.json') == before.read('补译清单.json')
        assert archive.read('霞鹜文楷_OFL.txt') == before.read('霞鹜文楷_OFL.txt')
        translations = json.loads(archive.read('辞典补译清单.json'))
        assert len(translations) == 244
    changed = {}
    counts = Counter()
    for leaf in ('DATA.cpk', 'SYSTEM.cpk'):
        before = CPK(str(PREVIOUS / 'cpk' / leaf))
        after = CPK(str(independent / leaf))
        assert [r['name'] for r in before.entries] == [r['name'] for r in after.entries]
        for old, new in zip(before.entries, after.entries):
            a = before._read(old['offset'], old['FileSize'])
            b = after._read(new['offset'], new['FileSize'])
            if a == b:
                counts['unchanged_packed_members'] += 1
                continue
            assert new['name'] in {'SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT', 'window/font/msgfont.ffu', 'window/font/sysfont.ffu'}
            changed[new['name']] = after.raw(new)
        before.f.close()
        after.f.close()
    assert len(changed) == 4 and counts['unchanged_packed_members'] == 280
    required = set(json.loads((OUT / 'required_characters.json').read_text('utf-8')))
    old_required = set(json.loads((PREVIOUS / 'required_characters.json').read_text('utf-8')))
    proofs = json.loads((OUT / 'font_proof.json').read_text('utf-8'))
    fonts = {}
    native_fonts = {}
    for label in ('msgfont', 'sysfont'):
        blob = changed['window/font/' + label + '.ffu']
        font = read_uf(blob)
        fonts[label] = font
        old = read_uf((PREVIOUS / 'fonts' / (label + '.ffu')).read_bytes())
        assert font.prefix == old.prefix and font.footer == old.footer
        for char in old_required:
            assert font.glyphs[font.mapping[utf8key(char)]] == old.glyphs[old.mapping[utf8key(char)]]
        proof = proofs[label]
        face = ImageFont.truetype(str(FONT), proof['font_size'])
        for char in required:
            actual = font.glyphs[font.mapping[utf8key(char)]]
            assert actual == glyph(face, char, proof['pixel_height'], proof['baseline'], palette=font.prefix)
        native_fonts[label] = native_font_proof(blob, required - old_required)
        counts['font_pixels_verified'] += len(required)
    source = {}
    new = {}
    native = {}
    lines = []
    distribution = Counter()
    max_bytes = 0
    for mode, name in enumerate(('SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT')):
        original = (OUT / 'nonstcm' / name).read_bytes()
        blob = changed[name]
        a, b = (read(original), read(blob))
        assert len(a) == len(b) == (136 if mode == 0 else 108)
        source[name], new[name] = (a, b)
        values = {}
        for old, row in zip(a, b):
            for key in ('id', 'group', 'key', 'index', 'offset'):
                assert old[key] == row[key]
            assert row['reading'] == ''
            assert not re.search('[ぁ-ゖァ-ヺー]', row['term'] + row['definition'])
            for field in ('term', 'reading', 'definition'):
                values[row['index'], field] = row[field]
            count = len(row['definition'].split('#n'))
            distribution[count] += 1
            for line in row['definition'].split('#n'):
                assert measure(line, fonts['msgfont']) <= AVAILABLE + 1e-06
                lines.append(line)
            max_bytes = max(max_bytes, len(row['definition'].encode('utf-8')) + 1)
        checked, _ = rewrite(original, values)
        assert blob == checked
        native[name] = verify_native(blob, mode)
        counts['glossary_entries'] += len(b)
        counts['readings_cleared'] += len(b)
    for row in translations:
        actual = new[row['file']][row['index']]
        assert actual['term'] == row['term']
        assert actual['definition'] == row['definition']
        assert actual['definition'].replace('#n', '') == row['translation']
        assert actual['reading'] == row['reading'] == ''
    assert max_bytes <= 698
    placement = native_advance(changed['window/font/msgfont.ffu'], lines, height=42, spacing=2, limit=776)
    result = {'status': 'independent_readback_pass', 'archive': str(archive_path), 'archive_sha256': summary['archive_sha256'], 'archive_bytes': summary['archive_bytes'], 'version': '0.2.1', 'title_id': TID, 'counts': dict(counts), 'changed_members': sorted(changed), 'base_story_system_and_images_unchanged': True, 'groups_keys_ids_and_order_unchanged': True, 'line_distribution': dict(distribution), 'max_definition_bytes_with_nul': max_bytes, 'native_loader': native, 'new_font_characters_native': native_fonts, 'native_layout_lines': placement['sampled_lines'], 'runtime_tested': False}
    (OUT / 'independent_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in ('native_loader', 'new_font_characters_native')}, ensure_ascii=False, indent=2), flush=True)
    checkpoint(_ptp_config.value('text_data_0727ed91dc'))
if __name__ == '__main__':
    main()
