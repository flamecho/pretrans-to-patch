"""Integrate and independently verify the native 1.0.2 story and dictionary patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import tempfile
import zipfile
from audit_shini_translation import flat_nso, shini
from prepare_shini import archive
from shini_dictionary import BUILD_ID
from shini_font import Map, atlas, box, scan_unicode_table
from shini_script_candidate import CTRL, read_operands, pack_archive, text_target
from verify_shini_dictionary import verify as verify_dictionary, verify_unicode
TITLE = '0100AFA01750C000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
IPS_NAME = f'atmosphere/exefs_patches/Shini_zh_102/{BUILD_ID}.ips'
ASSETS = ('SCRDATA.BIN', 'SCRDATA.ARC', 'FONTDATA.BIN', 'FONTDATA.ARC')

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def load(work, name):
    return json.loads((work / name).read_text('utf-8'))

def read_arc(index, raw):
    entries, data = archive.load(index, raw)
    return {entry['name']: archive.unpack_entry(data, entry) for entry in entries}

def build(work, target, font_license):
    source = load(work, 'source_verification.json')
    assert source['update']['version'] == 131072
    font = load(work, 'font_candidate/font_summary.json')
    script = load(work, 'script_candidate/script_summary.json')
    dictionary = load(work, 'dictionary_candidate/dictionary_summary.json')
    mappings = font.pop('text_encoding')
    extension = font.pop('extension')
    font_source = work / 'resources'
    entries, _ = archive.load(font_source / 'FONTDATA.BIN', font_source / 'FONTDATA.ARC')
    blobs = {row['name']: (work / (row['name'] + '.bin')).read_bytes() for row in entries}
    blobs['FONTMARU'] = (work / 'font_candidate/FONTMARU').read_bytes()
    table = (work / 'font_candidate/UNICODE_SJIS').read_bytes()
    blobs['UNICODE_SJIS'] = table
    assert sha(blobs['FONTMARU']) == font['font_sha256'] and sha(table) == font['unicode_sha256']
    font_index, font_pack = pack_archive(entries, blobs)
    payload = {PREFIX + 'FONTDATA.BIN': font_index, PREFIX + 'FONTDATA.ARC': font_pack}
    payload.update({PREFIX + n: (work / 'script_candidate' / n).read_bytes() for n in ASSETS[:2]})
    patch = (work / 'dictionary_candidate' / (BUILD_ID + '.ips')).read_bytes()
    payload[IPS_NAME] = patch
    assert sha(patch) == dictionary['ips_sha256']
    source_summary = {k: v for k, v in source.items() if k != 'main_update_sha256'}
    for key in ('base', 'update'):
        source_summary[key] = {k: v for k, v in source[key].items() if k != 'source'}
    report = {'title_id': TITLE, 'patch_version': '0.1.0', 'application_version': '1.0.2', 'update_version': 131072, 'source': source_summary, 'main_update_sha256': source['main_update_sha256'], 'font': font, 'scripts': script['coverage'], 'dictionary': {k: v for k, v in dictionary.items() if k not in ('storage', 'display_translations', 'supplemental')}, 'unicode_aliases': len(extension), 'database_sha256': load(work, 'translation_audit.json')['database_sha256'], 'runtime_tested': False}
    assert report['scripts']['checked_instructions'] == 225567
    with zipfile.ZipFile(target, 'x', zipfile.ZIP_DEFLATED) as z:
        for name, item in payload.items():
            z.writestr(name, item)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        z.writestr('补译及适配来源.json', json.dumps({'新增补译': dictionary['supplemental'], '姓名及排版适配': script['adaptations']}, ensure_ascii=False, indent=2))
        z.writestr('字体编码扩展.json', json.dumps(extension, ensure_ascii=False, indent=2))
        z.writestr('SHA256SUMS.txt', ''.join((sha(data) + '  ' + name + '\n' for name, data in sorted(payload.items()))))
        z.write(font_license, '霞鹜文楷_OFL.txt')
        z.writestr('安装说明.txt', f"死神と少女 Nintendo Switch 简体中文剧情测试补丁 v0.1.0\n适用标题 ID {TITLE}{_ptp_config.value('text_data_da1026599b')}")

def read_text(raw, reverse):
    out = []
    i = 0
    while i < len(raw):
        length = 2 if 129 <= raw[i] <= 159 or 224 <= raw[i] <= 252 else 1
        part = raw[i:i + length]
        out.append(reverse[part] if part in reverse else part.decode('cp932'))
        i += length
    return ''.join(out)

def verify_scripts(work, source, patched, reverse):
    assert list(source) == list(patched) and len(source) == 461
    rows = defaultdict(dict)
    with (work / 'aligned_rows.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            rows[row['script']][row['offset'], row['operand']] = row
    counts = Counter()
    for name, old in source.items():
        new = patched[name]
        before, err1 = shini.D.disasm(old)
        after, err2 = shini.D.disasm(new)
        assert not (err1 or err2) and old[:16] == new[:16] and (len(before) == len(after))
        for a, b in zip(before, after):
            pos, op, size, ident, _ = a
            pos2, op2, size2, id2, _ = b
            assert (op, ident) == (op2, id2)
            oa = read_operands(old, pos, size)
            ob = read_operands(new, pos2, size2)
            assert len(oa) == len(ob)
            for i, (x, y) in enumerate(zip(oa, ob)):
                row = rows[name].pop((pos, i), None)
                if row is None:
                    assert x == y, (name, ident)
                else:
                    assert x[0] == y[0] == 3 and row['op'] == op
                    original = x[1].decode('cp932')
                    actual = read_text(y[1], reverse)
                    if op == shini.OPT_OP:
                        original, flag = original.rsplit(',', 1)
                        actual, new_flag = actual.rsplit(',', 1)
                        assert new_flag == flag
                    assert CTRL.findall(original) == CTRL.findall(actual), (name, ident)
                    expected = text_target(row, original, [])
                    visible = re.sub('#[^#]{0,80}#|@[zZ0]|\\\\[du]|\\$', '', actual)
                    assert re.sub('\\\\n\\u3000*', '', visible) == expected, (name, ident, actual, expected)
                    counts['translated_operands'] += 1
            counts['verified_commands'] += 1
        assert not rows[name]
        counts['modified_scripts'] += old != new
    assert counts['translated_operands'] == 44373 and counts['verified_commands'] == 225567
    return dict(counts)

def verify(work, target):
    src = work / 'resources'
    main = (work / 'main').read_bytes()
    source_summary = load(work, 'source_verification.json')
    assert sha(main) == source_summary['main_update_sha256'] and main[64:96].hex() == BUILD_ID
    assert flat_nso(main) == (work / 'main.flat').read_bytes()
    with zipfile.ZipFile(target) as z, tempfile.TemporaryDirectory(prefix='shini_zip_', dir=work) as directory:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        contents = {name: z.read(name) for name in z.namelist() if name.startswith('atmosphere/')}
        assert set(contents) == {PREFIX + n for n in ASSETS} | {IPS_NAME}
        checks = {path: digest for digest, path in (s.split('  ', 1) for s in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert checks == {name: sha(blob) for name, blob in contents.items()}
        for name in ASSETS:
            assert sha((src / name).read_bytes()) == source_summary['romfs'][name]['sha256']
            (Path(directory) / name).write_bytes(contents[PREFIX + name])
        font = read_arc(Path(directory) / 'FONTDATA.BIN', Path(directory) / 'FONTDATA.ARC')
        orig = read_arc(src / 'FONTDATA.BIN', src / 'FONTDATA.ARC')
        assert list(font) == list(orig)
        assert all((data == orig[name] for name, data in font.items() if name not in ('FONTMARU', 'UNICODE_SJIS')))
        fsummary = load(work, 'font_candidate/font_summary.json')
        report = json.loads(z.read('校验报告.json'))
        assert not report['runtime_tested']
        assert sha(font['FONTMARU']) == fsummary['font_sha256'] and sha(font['UNICODE_SJIS']) == fsummary['unicode_sha256']
        image = atlas(font['FONTMARU'])
        old_image = atlas(orig['FONTMARU'])
        codes = scan_unicode_table(font['UNICODE_SJIS'])
        mapping = Map(flat_nso(main))
        extension = json.loads(z.read('字体编码扩展.json'))
        assert extension == fsummary['extension']
        reverse = {}
        for item in extension:
            c = item['char']
            code = bytes.fromhex(item['code'])
            n = item['glyph']
            assert code not in reverse and mapping.index(int.from_bytes(code, 'big')) == n and (code in codes[c])
            tile = image.crop(box(n))
            assert tile.getextrema()[1] > 0 and tile.tobytes() != old_image.crop(box(n)).tobytes()
            reverse[code] = c
        assert len(reverse) == 1020
        old = read_arc(src / 'SCRDATA.BIN', src / 'SCRDATA.ARC')
        new = read_arc(Path(directory) / 'SCRDATA.BIN', Path(directory) / 'SCRDATA.ARC')
        counts = verify_scripts(work, old, new, reverse)
        dict_stats = verify_dictionary(work, contents[IPS_NAME])
        unicode_stats = verify_unicode(work, font['UNICODE_SJIS'])
    counts.update(dict_stats, **unicode_stats, font_extension_pixels=len(reverse), runtime_tested=False, archive_sha256=sha(target.read_bytes()), archive_bytes=target.stat().st_size)
    (work / 'zip_verification.json').write_text(json.dumps(counts, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('ZIP independent readback PASS', json.dumps(counts, ensure_ascii=False), flush=True)
    return counts
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('package', type=Path)
    p.add_argument('--verify-only', action='store_true')
    a = p.parse_args()
    if not a.verify_only:
        build(a.work, a.package, Path(__file__).resolve().parents[1] / 'resources/fonts/OFL.txt')
    verify(a.work, a.package)
