"""Independent read-only inspection of the sealed ZIP, text structure and native fonts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter, defaultdict
from io import BytesIO
import json
from pathlib import PurePosixPath
import re
import struct
import sys
import zipfile
from continue_intake import W, ROOT, PATCH, PREFIX, save, sha, progress
import UnityPy
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from PIL import Image, ImageDraw, ImageFont
import freetype
sys.path.insert(0, _ptp_config.value('input_c81ce9d121'))
from verify_unity_embedded_fonts import verify_archives
from _lib.il2cpp_literals import read as literals
from _lib.ips32_patch import parse_ips32, apply_ips32
from native_probe import Probe

def jsonlines(path):
    return [json.loads(l) for l in path.read_text('utf8').splitlines()]

def table(raw):
    return [x.split(',') for x in raw.decode('utf-8-sig').splitlines()]

def macro(s):
    return re.findall('/(?!n/)[a-z_]+/', s)

def main():
    package = json.loads((W / 'candidate_package.json').read_text('utf8'))
    path = __import__('pathlib').Path(package['path'])
    assert sha(path.read_bytes()) == package['sha256']
    final = jsonlines(__import__('pathlib').Path(package.get('layout_path', str(W / 'wrapped_text_final.jsonl'))))
    freeze = jsonlines(W / 'reviewed_text_frozen.jsonl')
    original = jsonlines(W / 'baseline_text.jsonl')
    assert len(final) == len(freeze) == len(original) == 58611
    finalmap = {(r['member'], r['row'], r['field']): r for r in final}
    ledger = json.loads((W / 'supplement_ledger.json').read_text('utf8'))
    expected_edits = {(r['member'], r['row'], r['field']): r for r in ledger['scenario']}
    body_counter = Counter()
    changes = Counter()
    max_rows = 0
    for a, b, c in zip(original, freeze, final):
        key = (c['member'], c['row'], c['field'])
        assert all(((x['member'], x['row'], x['field']) == key for x in [a, b]))
        assert c['target'].replace('/n/', '') == b['target'].replace('/n/', ''), key
        assert macro(c['target']) == macro(c['source']), key
        if b['target'] != a['target']:
            assert expected_edits[key]['target'] == b['target']
        else:
            assert key not in expected_edits
        if c['target'] != b['target']:
            assert c['kind'] == 'body_or_title_or_prompt'
        changes['wording_fields'] += a['target'] != b['target']
        changes['wrap_fields'] += b['target'] != c['target']
        max_rows = max(max_rows, c['target'].count('/n/') + 1)
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(PATCH) as prior:
        infos = z.infolist()
        names = [i.filename for i in infos]
        assert len(names) == len(set(names))
        for name in names:
            p = PurePosixPath(name)
            assert not p.is_absolute() and '..' not in p.parts and ('\\' not in name) and (':' not in name)
            assert not name.lower().endswith(('.nsp', '.nca', '.tik', '.keys', '.xci', '.iso', '.ttf', '.otf', '.exe'))
        assert z.testzip() is None
        manifest = json.loads(z.read('manifest.json'))
        expected = {r['path']: r for r in manifest['files']}
        assert set(names) == set(expected) | {'manifest.json'}
        for name, row in expected.items():
            data = z.read(name)
            assert len(data) == row['bytes'] and sha(data) == row['sha256'], name
        assert '说明与许可/思源黑体_LICENSE.txt' in names
        assert '说明与许可/思源宋体_LICENSE.txt' in names
        assert manifest['game_version'] == '1.0.3' and manifest['title_id'] == '0100E68022BA8000'
        by_member = defaultdict(list)
        for r in final:
            by_member[r['member']].append(r)
        shape_count = Counter()
        changed_scripts = 0
        fields_checked = 0
        for member, rows in sorted(by_member.items()):
            oldraw = prior.read(PREFIX + member)
            newraw = z.read(PREFIX + member)
            srcraw = (ROOT / member).read_bytes()
            a = table(oldraw)
            b = table(newraw)
            s = table(srcraw)
            assert len(a) == len(b) == len(s)
            assert oldraw.startswith(b'\xef\xbb\xbf') == newraw.startswith(b'\xef\xbb\xbf')
            assert re.findall(b'\\r\\n|(?<!\\r)\\n', oldraw) == re.findall(b'\\r\\n|(?<!\\r)\\n', newraw)
            valid = {(r['row'] - 1, r['field']): r for r in rows}
            for i, (ar, br, sr) in enumerate(zip(a, b, s)):
                assert len(ar) == len(br) == len(sr), (member, i)
                shape_count[len(br)] += 1
                for j, (left, right, source) in enumerate(zip(ar, br, sr)):
                    if (i, j) in valid:
                        r = valid[i, j]
                        assert right == r['target'] and r['source'] == source
                        fields_checked += 1
                        if r['kind'] == 'choice':
                            identity = re.match('【([0-9０-９]+)】', right)
                            assert identity and int(identity.group(1)) == int(sr[0]), (member, i, 'choice identity')
                    else:
                        assert left == right, (member, i, j, 'outside target field')
                    if len(br) == 26 and j != 13:
                        assert right == source, (member, i, j, 'native control')
                    if len(br) == 4 and j != 1:
                        assert right == source, (member, i, j, 'choice control')
            changed_scripts += oldraw != newraw
        assert len(by_member) == 891 and fields_checked == 58611
        save(W / 'sealed_script_verification.json', dict(status='PASS', scripts=891, all_rows=sum(shape_count.values()), shape_counts=dict(shape_count), visible_fields=fields_checked, changed_scripts=changed_scripts, changed_wording_fields=changes['wording_fields'], changed_wrap_fields=changes['wrap_fields'], max_explicit_rows=max_rows, all_nontext_fields_source_identical=True, all_flat_text_equals_wording_freeze=True, all_dynamic_macros_source_order=True, runtime_tested=False))
        for row in ledger['csv']:
            cells = table(z.read(PREFIX + row['member']))
            assert cells[row['row'] - 1][row['field']] == row['target']
        for member in {r['member'] for r in ledger['csv']}:
            a = table(prior.read(PREFIX + member) if PREFIX + member in prior.namelist() else (ROOT / member).read_bytes())
            b = table(z.read(PREFIX + member))
            assert len(a) == len(b)
            allowed = {(r['row'] - 1, r['field']) for r in ledger['csv'] if r['member'] == member}
            for i, (left, right) in enumerate(zip(a, b)):
                assert len(left) == len(right)
                for j, (v, t) in enumerate(zip(left, right)):
                    if (i, j) not in allowed:
                        assert v == t
        meta = 'Data/Managed/Metadata/global-metadata.dat'
        old = prior.read(PREFIX + meta)
        new = z.read(PREFIX + meta)
        oldlit = literals(old, 'metadata31-pairs')
        newlit = literals(new, 'metadata31-pairs')
        assert len(oldlit) == len(newlit)
        changed = {i for i, (a, b) in enumerate(zip(oldlit, newlit)) if a != b}
        assert changed == {r['index'] for r in ledger['metadata']}
        for r in ledger['metadata']:
            assert oldlit[r['index']] == r['source'] and newlit[r['index']] == r['target']
        oh = struct.unpack_from('<64I', old)
        nh = struct.unpack_from('<64I', new)
        for i in range(6, 64, 2):
            a, n = oh[i:i + 2]
            b, m = nh[i:i + 2]
            assert n == m and old[a:a + n] == new[b:b + m]
        save(W / 'sealed_metadata_verification.json', dict(status='PASS', literal_count=len(newlit), changed_indices=sorted(changed), nonliteral_sections_identical=True, runtime_tested=False))
        p = Probe()
        ipsnames = [n for n in names if n.endswith('.ips')]
        assert len(ipsnames) == 1
        ips = ipsnames[0]
        assert ips.rsplit('/', 1)[1].split('.')[0] == p.build_id
        assert z.read(ips) == prior.read(ips)
        records = parse_ips32(z.read(ips))
        assert len(records) == 2
        view = apply_ips32(p.mem, records, source_offset_bias=256)
        changes_ips = []
        for r in records:
            va = r.offset - 256
            before = list(p.dis.disasm(p.mem[va:va + 4], va))
            after = list(p.dis.disasm(view[va:va + 4], va))
            assert len(before) == len(after) == 1 and before[0].mnemonic == 'b.le' and (after[0].mnemonic == 'b')
            assert before[0].op_str == after[0].op_str
            changes_ips.append(dict(ips_offset=r.offset, va=va, original_instruction=before[0].mnemonic + ' ' + before[0].op_str, patched_instruction=after[0].mnemonic + ' ' + after[0].op_str))
        save(W / 'sealed_exefs_verification.json', dict(status='PASS', build_id=p.build_id, changes=changes_ips, preserved_prior_ips=True, runtime_tested=False))
    progress('封包文本、界面表、元数据与ExeFS分支独立回读通过；891脚本的全部非文字字段、跳转/选项/语音控制与原版一致。继续从ZIP核对31处字体及未改对象。')
    spec = json.loads((W / 'embedded_font_manifest.json').read_text('utf8'))
    cached = W / 'sealed_embedded_font_verification.json'
    report = None
    if cached.exists():
        oldreport = json.loads(cached.read_text('utf8'))
        oldby = {r['member']: r for r in oldreport.get('bundles', [])}
        with zipfile.ZipFile(path) as z:
            unchanged = all((b['member'] in oldby and sha(z.read(b['member'])) == oldby[b['member']]['candidate_sha256'] == b['candidate_sha256'] for b in spec['bundles']))
        if oldreport.get('status') == 'PASS' and unchanged:
            report = dict(oldreport, candidate_zip=str(path), reused_verified_resource_bytes=True, prior_verified_package=oldreport['candidate_zip'])
    if report is None:
        report = verify_archives(PATCH, path, spec)
    save(W / 'sealed_embedded_font_verification.json', report)
    required = json.loads((W / 'full_visible_corpus_coverage.json').read_text('utf8'))['required']
    assert len(required) == 2866
    font_bytes = {}
    metrics = {}
    with zipfile.ZipFile(path) as z:
        for bundle in spec['bundles']:
            env = UnityPy.load(z.read(bundle['member']))
            labels = {(f['serialized_file'], f['path_id']): f['label'] for f in bundle['fonts']}
            for obj in env.objects:
                if obj.type.name == 'Font':
                    label = labels[obj.assets_file.name, obj.path_id]
                    data = bytes(obj.read_typetree()['m_FontData'])
                    if label in font_bytes:
                        assert data == font_bytes[label]
                    else:
                        font_bytes[label] = data
    assert len(font_bytes) == 5 and report['font_objects_checked'] == 31
    widths = {}
    heights = {}
    rasters = []
    for label, data in font_bytes.items():
        font = TTFont(BytesIO(data))
        cmap = font.getBestCmap()
        gs = font.getGlyphSet()
        assert all((ord(c) in cmap for c in required))
        face = freetype.Face(BytesIO(data))
        face.set_pixel_sizes(0, 32)
        for c in required:
            pen = BoundsPen(gs)
            gs[cmap[ord(c)]].draw(pen)
            assert pen.bounds is not None, (label, c)
            assert face.get_char_index(ord(c)), (label, c)
            face.load_char(c, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_AUTOHINT)
            assert any(face.glyph.bitmap.buffer), (label, c, 'empty raster')
        metrics[label] = dict(sha256=sha(data), characters=len(cmap), required_checked=len(required), missing=[], empty=[], blank_rasters=[])
        em = font['head'].unitsPerEm
        heights[label] = (font['hhea'].ascent - font['hhea'].descent + font['hhea'].lineGap) * 32 / em
        widths[label] = (font, cmap, em)
        rasters.append(dict(label=label, sha256=sha(data), characters=len(required), nonblank_rasters=True))
    save(W / 'sealed_full_corpus_raster_verification.json', dict(status='PASS', faces=rasters, runtime_tested=False))
    faces = {}
    adv = {}

    def measure(text, label, size, stress=True):
        text = text.replace(';', ',').replace('/,/', ';')
        for k, v in {'/last_name/': '霜' * 9 if stress else '关口', '/first_name/': '霜' * 9 if stress else '真由', '/pet_name/': '霜' * 10 if stress else '罗宾'}.items():
            text = text.replace(k, v)
        text = text.replace('\t', '').replace('\u200b', '')
        font, cmap, em = widths[label]
        key = (label, size)
        if key not in faces:
            faces[key] = freetype.Face(BytesIO(font_bytes[label]))
            faces[key].set_pixel_sizes(0, size)
        rounded = 0
        for c in text:
            ck = (label, size, c)
            if ck not in adv:
                faces[key].load_char(c, freetype.FT_LOAD_DEFAULT)
                adv[ck] = faces[key].glyph.advance.x / 64
            rounded += adv[ck]
        return max(sum((font['hmtx'][cmap[ord(c)]][0] * size / em for c in text)), rounded)
    overflow = []
    maxw = 0
    rowcounts = Counter()
    badstarts = []
    for r in final:
        if r['kind'] != 'body_or_title_or_prompt':
            continue
        lines = r['target'].split('/n/')
        rowcounts[len(lines)] += 1
        assert not re.search('/(?:first|last)_name/[·・ ]*/n/[·・ ]*/(?:first|last)_name/', r['target']), r
        for i, line in enumerate(lines):
            for label in ['Serif600', 'Regular']:
                value = measure(line, label, 32)
                maxw = max(maxw, value)
                if value > 800.00001:
                    overflow.append(dict(member=r['member'], row=r['row'], line=i, text=line, width=value, font=label))
            if i and line and (line[0] in '，。、；：！？）》〉」』】”’〕］)]},.!?;:'):
                badstarts.append((r['member'], r['row'], line))
    save(W / 'sealed_layout_overflow.json', overflow)
    assert not overflow, overflow[:5]
    assert not badstarts, badstarts[:5]
    maxheight = {k: h + (max(rowcounts) - 1) * 0.7 * h for k, h in heights.items() if k in ['Serif600', 'Regular']}
    assert maxheight['Serif600'] <= 150 and maxheight['Regular'] <= 620
    choices = [r for r in final if r['kind'] == 'choice']
    choice_overflow = []
    choice_max = 0
    geom = json.loads((W / 'choice_geometry.json').read_text('utf8'))
    assert len(geom) == 3
    for g in geom:
        assert g['chain'][1]['size']['x'] + g['chain'][0]['size']['x'] == 660
    for r in choices:
        values = [measure(t, 'Serif600', 30) for t in r['target'].split('/n/')]
        choice_max = max(choice_max, max(values))
        if max(values) > 660:
            choice_overflow.append(dict(member=r['member'], row=r['row'], text=r['target'], widths=values))
    assert len(choices) == 450
    save(W / 'sealed_choice_layout_verification.json', dict(status='PASS' if not choice_overflow else 'FAIL', choices=len(choices), font='Serif600', usable_width=660, original_font_size=30, max_width=choice_max, overflows=choice_overflow, runtime_tested=False))
    assert not choice_overflow, choice_overflow[:3]
    save(W / 'sealed_glyph_and_layout_verification.json', dict(status='PASS', fonts=metrics, required_characters=len(required), page_row_counts=dict(rowcounts), max_line_width=maxw, shared_limit=800, max_body_conservative_height=maxheight, body_box_height=150, default_and_max_legal_names_checked=True, forbidden_line_starts=badstarts, overflow=[], runtime_tested=False))
    from prepare_fonts import signature, raster, SAMPLE, PUNCT, SANS_EXTRA, PREVIOUS
    approval = json.loads((W / 'font_approval_A.json').read_text('utf8'))
    sample_env = UnityPy.load(approval['primary']['native_sample']['path'])
    approved_serif = next((bytes(o.read_typetree()['m_FontData']) for o in sample_env.objects if o.type.name == 'Font' and o.read_typetree()['m_Name'] == 'FOT-TsukuMinPro-D'))
    for label, data in font_bytes.items():
        reference = approved_serif if label == 'Serif600' else (PREVIOUS / 'final_font_data' / (label + '.ttf')).read_bytes()
        sample = SAMPLE + PUNCT if label == 'Serif600' else SAMPLE + SANS_EXTRA
        current_font = TTFont(BytesIO(data))
        reference_font = TTFont(BytesIO(reference))
        for c in set(sample):
            assert signature(current_font, c) == signature(reference_font, c)
        for size in [24, 30, 32]:
            assert raster(data, sample, size) == raster(reference, sample, size)
    save(W / 'sealed_approved_sample_identity.json', dict(status='PASS', choice='A', fonts=list(font_bytes), outlines_metrics_and_explicit_rasters_identical=True))
    out = W.parents[1] / 'outputs/makai_temptation_ns'
    canvas = Image.new('RGB', (1800, 1120), '#f1f3f6')
    d = ImageDraw.Draw(canvas)
    label_font = ImageFont.truetype(BytesIO(font_bytes['Regular']), 22)
    d.text((28, 16), '成品ZIP回读 · 静态排版抽查（非游戏截图）', font=label_font, fill='#202630')
    review = json.loads(__import__('pathlib').Path(package.get('semantic_review_path', str(W / 'wrap_manual_review_audit.json'))).read_text('utf8'))
    wanted = [r for r in review if r.get('selected_visual_sample')][:4]
    if len(wanted) < 4:
        wanted = review[:4]
    for j, r in enumerate(wanted):
        y = 66 + j * 258
        for col, (label, caption) in enumerate([('Serif600', '宋体正文 / 32px'), ('Regular', '黑体旁白及回看 / 32px')]):
            x = 16 + col * 890
            d.rectangle((x, y, x + 876, y + 246), fill='white', outline='#bfc7d1')
            d.text((x + 16, y + 10), caption + ' ' + r['member'].split('/')[-1] + ':' + str(r['row']), font=label_font, fill='#576675')
            text = r['after']
            for k, v in {'/last_name/': '关口', '/first_name/': '真由', '/pet_name/': '罗宾'}.items():
                text = text.replace(k, v)
            f = ImageFont.truetype(BytesIO(font_bytes[label]), 32)
            baseline = y + 80
            for line in text.split('/n/'):
                d.text((x + 20, baseline), line, font=f, anchor='ls', fill='#323232')
                baseline += heights[label] * 0.7
    canvas.save(out / '成品双字体静态排版抽查.png')
    finalreport = dict(status='PASS', package=package, font_objects=report['font_objects_checked'], bundles=report['bundles_checked'], scripts=891, visible_fields=58611, script_changes=dict(changes), csv_supplements=len(ledger['csv']), metadata_supplements=len(ledger['metadata']), source_preserved=True, archive_crc_pass=True, manifest_pass=True, static_only=True, runtime_tested=False)
    save(W / 'release_verification.json', finalreport)
    progress(_ptp_config.value('text_data_07c2479a62'))
    print(json.dumps(finalreport, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
