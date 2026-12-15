"""Package and independently read back the Glass Heart Princess native Switch story patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile
from build_bws_patch import CPK, check_simple_gtoc, repack
from bws_ffu_font import build as build_font, read_uf, utf8key
from ghp_stcm_rewrite import aligned, ghp, layout, NAMES, render, u
TITLE_ID = '01002AB02254C000'
PREFIX = f'atmosphere/contents/{TITLE_ID}/romfs/'
FONT_MEMBER = 'WINDOW/FONT/advfont.ffu'
ARCHIVES = ('STORY_01', 'STORY_02', 'SYSTEM')

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def source_font(work):
    archive = CPK(str(work / 'resources/SYSTEM.CPK'))
    try:
        member, = [e for e in archive.entries if e['name'] == FONT_MEMBER]
        data = archive.raw(member)
        assert len(data) == member['ExtractSize'] and data.startswith(b'FU')
        return data
    finally:
        archive.f.close()

def displayed_text(patched):
    return ghp.RE_STYLE.sub('', ghp.RE_NAME_INLINE.sub(lambda m: NAMES[int(m[1])], patched))

def build(work, output, font_path):
    title = (work / 'title.txt').read_text('ascii').strip().upper()
    assert title == TITLE_ID
    if output.exists():
        raise FileExistsError(output)
    scripts = aligned(work)
    glyphs = set(''.join(ghp.NAME.values()))
    notes = []
    for rows in scripts.values():
        for row in rows:
            text = ''.join(render(row, notes))
            glyphs.update((c for c in displayed_text(text) if ord(c) >= 32))
    atlas, font_info = build_font(source_font(work), font_path, glyphs)
    outputs = work / 'rebuilt_cpks'
    outputs.mkdir(exist_ok=True)
    changes = {archive: {} for archive in ARCHIVES}
    for archive, file in scripts:
        changes[archive][file] = (work / 'patched_scripts' / archive / file).read_bytes()
    changes['SYSTEM'][FONT_MEMBER] = atlas
    report = {'title_id': title, 'patch_version': '0.1.0', 'runtime_tested': False, 'cpk': {}, 'font': dict(font_info, sha256=sha(atlas), input_sha256=sha(font_path.read_bytes())), 'alignment': json.loads((work / 'alignment.json').read_text('utf-8')), 'scripts': json.loads((work / 'script_rebuild.json').read_text('utf-8'))}
    assert report['scripts']['reviewed_adaptations'] == notes
    for archive in ARCHIVES:
        name = archive + '.CPK'
        report['cpk'][name] = repack(work / 'resources' / name, outputs / name, changes[archive])
        print('CPK PASS', name, report['cpk'][name], flush=True)
    assert len(changes['STORY_01']) + len(changes['STORY_02']) == 190
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED) as z:
        for name in report['cpk']:
            z.write(outputs / name, PREFIX + name)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        z.writestr('安装说明.txt', f"Glass Heart Princess for Nintendo Switch 简体中文剧情测试补丁 v0.1.0\n适用标题 ID {TITLE_ID}{_ptp_config.value('text_data_0f8e9b2dd8')}")
        z.write(font_path.with_name('OFL.txt'), '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((row['output_sha256'] + '  ' + PREFIX + n + '\n' for n, row in report['cpk'].items())))
    return report

def check_script(old, new, rows, totals):
    before, refs1 = layout(old)
    after, refs2 = layout(new)
    assert len(before) == len(after) and len(refs1) == len(refs2)
    starts = list(before)
    command_map = dict(zip(before, after))
    fields = defaultdict(list)
    offsets = {}
    for row in rows:
        for field, text, k, role in row['records']:
            command = starts[bisect_right(starts, field) - 1]
            fields[command].append(field)
    for command, sequence in fields.items():
        new_start = command_map[command]
        old_pos = command
        new_pos = new_start
        for old_field in sorted(sequence):
            new_field = new_pos + old_field - old_pos
            old_len = u(old, old_field + 12)
            new_len = u(new, new_field + 12)
            assert u(new, new_field) == 0 and u(new, new_field + 4) * 4 == new_len and (u(new, new_field + 8) == 1)
            data = new[new_field + 16:new_field + 16 + new_len]
            end = data.index(0)
            assert not any(data[end:])
            offsets[old_field] = data[:end].decode('utf-8')
            old_pos = old_field + 16 + old_len
            new_pos = new_field + 16 + new_len
        assert old_pos <= command + before[command][2]
        assert new_pos + command + before[command][2] - old_pos == new_start + after[new_start][2]
    required = set()
    for row in rows:
        original = ''.join((r[1] for r in row['records']))
        actual = ''.join((offsets[r[0]] for r in row['records']))
        expected = row['translation']
        if '\u200b' in expected:
            assert expected.count('\u200b') == 2 and '表\u200b\u200b情' in expected
            expected = expected.replace('表\u200b\u200b情', '表情')
            totals['zero_width_normalizations'] += 1
        assert displayed_text(actual) == expected
        for field, text, *_ in row['records']:
            old_styles = [m for m in ghp.RE_STYLE.findall(text) if not m.startswith('#Name')]
            new_styles = [m for m in ghp.RE_STYLE.findall(offsets[field]) if not m.startswith('#Name')]
            assert old_styles == new_styles
        original_names = ghp.RE_NAME_INLINE.findall(original)
        new_names = ghp.RE_NAME_INLINE.findall(actual)
        if original_names != new_names:
            assert row['file'] == 'SCRIPT/922.DAT' and row['archive'] == 'STORY_01' and (original_names * 2 == new_names)
            totals['name_repeat_adaptations'] += 1
        if new_names:
            totals['dynamic_name_groups'] += 1
        if ghp.RE_STYLE.search(ghp.RE_NAME_INLINE.sub('', original)):
            totals['styled_groups'] += 1
        totals['choices' if row['records'][0][3] == 'CHOICE' else 'body'] += 1
        required.update((c for c in displayed_text(actual) if ord(c) >= 32))
    totals['modified_scripts'] += 1
    totals['commands'] += len(before)
    totals['references'] += len(refs1)
    return required

def verify(work, package):
    rows = aligned(work)
    totals = Counter()
    required = set(''.join(ghp.NAME.values()))
    font = None
    with zipfile.ZipFile(package) as z, tempfile.TemporaryDirectory(prefix='ghp_verify_', dir=work) as tmp:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        manifest = {path: digest for digest, path in (s.split('  ', 1) for s in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert set(manifest) == {PREFIX + name + '.CPK' for name in ARCHIVES}
        assert set(manifest) == {p for p in z.namelist() if p.startswith('atmosphere/')}
        report = json.loads(z.read('校验报告.json'))
        assert report['runtime_tested'] is False
        for archive in ARCHIVES:
            cpk_name = archive + '.CPK'
            member = PREFIX + cpk_name
            blob = z.read(member)
            p = Path(tmp) / cpk_name
            p.write_bytes(blob)
            cpk_path = work / 'resources' / cpk_name
            assert sha(blob) == manifest[member] == report['cpk'][cpk_name]['output_sha256']
            assert sha(cpk_path.read_bytes()) == report['cpk'][cpk_name]['source_sha256']
            old = CPK(str(cpk_path))
            new = CPK(str(p))
            try:
                assert len(old.entries) == len(new.entries)
                assert check_simple_gtoc(old) == check_simple_gtoc(new)
                assert old._read(old.hdr['EtocOffset'], old.hdr['EtocSize']) == new._read(new.hdr['EtocOffset'], new.hdr['EtocSize'])
                for old_member, new_member in zip(old.entries, new.entries):
                    name = old_member['name']
                    assert name == new_member['name'] and old_member['id'] == new_member['id']
                    if (archive, name) in rows:
                        original = (work / 'scripts' / archive / name).read_bytes()
                        patched = new.raw(new_member)
                        required.update(check_script(original, patched, rows[archive, name], totals))
                    elif archive == 'SYSTEM' and name == FONT_MEMBER:
                        font_bytes = new.raw(new_member)
                        font = read_uf(font_bytes)
                        orig = read_uf(old.raw(old_member))
                        assert sha(font_bytes) == report['font']['sha256']
                        assert all((font.mapping[key] == index for key, index in orig.mapping.items()))
                        assert len(font.glyphs) == report['font']['output_glyphs']
                        assert font.footer == orig.footer and font.prefix == orig.prefix
                    else:
                        assert old_member['ExtractSize'] == new_member['ExtractSize'] and old_member['FileSize'] == new_member['FileSize']
                        assert old._read(old_member['offset'], old_member['FileSize']) == new._read(new_member['offset'], new_member['FileSize'])
                        totals['unchanged_cpk_members'] += 1
            finally:
                old.f.close()
                new.f.close()
    assert font and all((utf8key(c) in font.mapping for c in required))
    assert totals['body'] == 35241 and totals['choices'] == 768 and (totals['modified_scripts'] == 190)
    assert totals['dynamic_name_groups'] == 337 and totals['styled_groups'] == 929
    assert totals['unchanged_cpk_members'] == 139 and totals['commands'] == 745763
    assert totals['name_repeat_adaptations'] == totals['zero_width_normalizations'] == 1
    totals['font_glyphs'] = len(font.glyphs)
    totals['required_glyphs'] = len(required)
    return dict(totals)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--font', type=Path, default=Path(__file__).resolve().parents[1] / 'resources/fonts/LXGWWenKai-Regular.ttf')
    p.add_argument('--verify-only', action='store_true')
    a = p.parse_args()
    if not a.verify_only:
        build(a.work, a.output, a.font)
    results = verify(a.work, a.output)
    results.update(archive_sha256=sha(a.output.read_bytes()), archive_bytes=a.output.stat().st_size, runtime_tested=False)
    (a.work / 'zip_verification.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('ZIP verify PASS', json.dumps(results, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
