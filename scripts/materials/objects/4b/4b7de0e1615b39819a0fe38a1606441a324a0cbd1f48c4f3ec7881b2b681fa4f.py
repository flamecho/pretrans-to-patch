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
from PIL import Image, ImageDraw, ImageFont
import freetype
sys.path.insert(0, _ptp_config.value('input_018e6a57ea'))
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
    assert len(final) == len(freeze) == len(original) == 68481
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
        assert len(by_member) == 1036 and fields_checked == 68481
        save(W / 'sealed_script_verification.json', dict(status='PASS', scripts=1036, all_rows=sum(shape_count.values()), shape_counts=dict(shape_count), visible_fields=fields_checked, changed_scripts=changed_scripts, changed_wording_fields=changes['wording_fields'], changed_wrap_fields=changes['wrap_fields'], max_explicit_rows=max_rows, all_nontext_fields_source_identical=True, all_flat_text_equals_wording_freeze=True, all_dynamic_macros_source_order=True, runtime_tested=False))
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
    progress('封包文本、界面表、元数据与ExeFS分支独立回读通过；1036脚本的全部非文字字段、跳转/选项/语音控制与原版一致。继续从ZIP核对54处字体及未改对象。')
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
    font_bytes = {}
    metrics = {}
    with zipfile.ZipFile(path) as z:
        for b in sorted(spec['bundles'], key=lambda b: 0 if b['member'].endswith('/charasel.jp') else 1):
            env = UnityPy.load(z.read(b['member']))
            labels = {(f['serialized_file'], f['path_id']): f['label'] for f in b['fonts']}
            for obj in env.objects:
                if obj.type.name == 'Font':
                    label = labels[obj.assets_file.name, obj.path_id]
                    if label not in font_bytes:
                        font_bytes[label] = bytes(obj.read_typetree()['m_FontData'])
            if len(font_bytes) == 4:
                break
    for label, data in font_bytes.items():
        font = TTFont(BytesIO(data))
        cmap = font.getBestCmap()
        missing = [c for c in required if ord(c) not in cmap]
        assert not missing
        empty = [c for c in required if font['glyf'][cmap[ord(c)]].numberOfContours == 0]
        assert not empty
        metrics[label] = dict(sha256=sha(data), characters=len(cmap), required_checked=len(required), missing=[], empty=[])
    data = font_bytes['Regular']
    font = TTFont(BytesIO(data))
    cmap = font.getBestCmap()
    em = font['head'].unitsPerEm
    face = freetype.Face(BytesIO(data))
    face.set_pixel_sizes(0, 32)
    adv = {}
    for c in set(required) | set('霜 '):
        face.load_char(c, freetype.FT_LOAD_DEFAULT)
        adv[c] = face.glyph.advance.x / 64

    def width(text, stress):
        text = text.replace(';', ',').replace('/,/', ';')
        for k, v in {'/last_name/': '霜' * 9 if stress else '关口', '/first_name/': '霜' * 9 if stress else '真由', '/pet_name/': '霜' * 10 if stress else '罗宾'}.items():
            text = text.replace(k, v)
        text = text.replace('\t', '')
        return max(sum((font['hmtx'][cmap[ord(c)]][0] * 32 / em for c in text)), sum((adv[c] for c in text)))
    overflow = []
    maxw = 0
    rowcounts = Counter()
    badstarts = []
    for r in final:
        if r['kind'] != 'body_or_title_or_prompt':
            continue
        lines = r['target'].split('/n/')
        rowcounts[len(lines)] += 1
        for i, line in enumerate(lines):
            value = width(line, True)
            maxw = max(maxw, value)
            if value > 800.00001:
                overflow.append(dict(member=r['member'], row=r['row'], line=i, text=line, width=value))
            if i and line and (line[0] in '，。、；：！？）》〉」』】”’〕］)]},.!?;:'):
                badstarts.append((r['member'], r['row'], line))
    save(W / 'sealed_layout_overflow.json', overflow)
    assert not overflow, overflow[:5]
    assert not badstarts, badstarts[:5]
    maxheight = (font['hhea'].ascent - font['hhea'].descent + font['hhea'].lineGap) * 32 / em + (max(rowcounts) - 1) * 0.7 * (font['hhea'].ascent - font['hhea'].descent + font['hhea'].lineGap) * 32 / em
    assert maxheight <= 150 and maxheight <= 620
    choices = [r for r in final if r['kind'] == 'choice']
    choice_overflow = []
    choice_max = 0
    geom = json.loads((W / 'choice_geometry.json').read_text('utf8'))
    assert len(geom) == 3
    for g in geom:
        assert g['chain'][1]['size']['x'] + g['chain'][0]['size']['x'] == 660
    choiceface = freetype.Face(BytesIO(data))
    choiceface.set_pixel_sizes(0, 30)
    for r in choices:
        text = r['target']
        for k, v in {'/last_name/': '霜' * 9, '/first_name/': '霜' * 9, '/pet_name/': '霜' * 10}.items():
            text = text.replace(k, v)
        widths = []
        for line in text.split('/n/'):
            vv = 0
            for c in line:
                choiceface.load_char(c, freetype.FT_LOAD_DEFAULT)
                vv += choiceface.glyph.advance.x / 64
            widths.append(vv)
        choice_max = max(choice_max, max(widths))
        if max(widths) > 660:
            choice_overflow.append(dict(member=r['member'], row=r['row'], text=text, widths=widths))
    save(W / 'sealed_choice_layout_verification.json', dict(status='PASS' if not choice_overflow else 'FAIL', choices=len(choices), usable_width=660, original_font_size=30, max_width=choice_max, overflows=choice_overflow, runtime_tested=False))
    assert not choice_overflow, choice_overflow[:3]
    save(W / 'sealed_glyph_and_layout_verification.json', dict(status='PASS', fonts=metrics, required_characters=len(required), page_row_counts=dict(rowcounts), max_line_width=maxw, shared_limit=800, max_body_conservative_height=maxheight, body_box_height=150, default_and_max_legal_names_checked=True, forbidden_line_starts=badstarts, overflow=[], runtime_tested=False))
    out = W.parents[1] / 'outputs/makai_captivation_ns'
    canvas = Image.new('RGB', (1200, 1050), '#f1f3f6')
    d = ImageDraw.Draw(canvas)
    label_font = ImageFont.truetype(BytesIO(data), 22)
    text_font = ImageFont.truetype(BytesIO(data), 32)
    d.text((32, 20), '成品ZIP回读 · 静态排版抽查（非游戏截图）', font=label_font, fill='#202630')
    examples = []
    for rr in json.loads((W / 'wrap_manual_review_audit.json').read_text('utf8')):
        if rr['index'] in [1, 37, 134, 203]:
            examples.append(rr)
    for j, r in enumerate(examples):
        y = 75 + j * 235
        d.rounded_rectangle((25, y, 1175, y + 215), radius=8, fill='white', outline='#bfc7d1')
        d.text((44, y + 14), r['member'].split('/')[-1] + ':' + str(r['row']) + ' ｜32px / 正文原行距', font=label_font, fill='#576675')
        text = r['after']
        for k, v in {'/last_name/': '关口', '/first_name/': '真由', '/pet_name/': '罗宾'}.items():
            text = text.replace(k, v)
        baseline = y + 88
        for line in text.split('/n/'):
            d.text((50, baseline), line, font=text_font, anchor='ls', fill='#323232')
            baseline += 32.4352
    canvas.save(out / '成品静态排版抽查.png')
    finalreport = dict(status='PASS', package=package, font_objects=report['font_objects_checked'], bundles=report['bundles_checked'], scripts=1036, visible_fields=68481, script_changes=dict(changes), csv_supplements=len(ledger['csv']), metadata_supplements=len(ledger['metadata']), source_preserved=True, archive_crc_pass=True, manifest_pass=True, static_only=True, runtime_tested=False)
    save(W / 'release_verification.json', finalreport)
    progress(_ptp_config.value('text_data_3aa6687a4d'))
    print(json.dumps(finalreport, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
