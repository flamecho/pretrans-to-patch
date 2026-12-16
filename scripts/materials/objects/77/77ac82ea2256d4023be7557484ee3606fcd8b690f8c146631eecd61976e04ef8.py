"""Independent final-ZIP reader: native objects, strings, glyphs, rows and restore."""
from collections import Counter
import copy
import importlib.util
import json
import math
import re
import shutil
import struct
import sys
import zipfile

from PIL import Image, ImageDraw, ImageFont
import UnityPy

from analyze_resources import framework
from make_preview import decode, font_image
from project import *

PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
FILES = {'Data/data.unity3d', 'Data/StreamingAssets/ab_switch/data',
         'Data/StreamingAssets/ab_switch/script', 'Data/Managed/Metadata/global-metadata.dat'}
CLOSING = set('，。！？、；：）〕〉》」』】〗〙〛’”.,!?;:%％')


def text_records(text):
    """Independent reader, preserving complete non-body skeleton verbatim."""
    lines = text.splitlines(keepends=True)
    result, skeleton, i = [], [], 0
    while i < len(lines):
        line = lines[i]
        skeleton.append(line)
        i += 1
        # Source includes the preserved historical spelling '@talk、'. Its
        # punctuation terminator is a command boundary, not body text.
        if re.match(r'\s*@talk\b', line):
            body = []
            while i < len(lines) and not lines[i].strip().startswith('@'):
                candidate = lines[i]
                if candidate.strip() and candidate.lstrip()[0] not in ';*':
                    body.append(candidate.rstrip('\r\n'))
                    if not skeleton or skeleton[-1] != '\0BODY\0':
                        skeleton.append('\0BODY\0')
                else:
                    skeleton.append(candidate)
                i += 1
            if body:
                result.append(('dialogue', body))
        elif re.match(r'\s*@choice\b', line):
            m = re.search(r'\btext=(.*?)(?=\s+file=|;|$)', line.rstrip('\r\n'))
            assert m
            result.append(('choice', [m[1]]))
    return result, ''.join(skeleton)


def literals(blob):
    sig, version, off, size, pool, pool_size = struct.unpack_from('<6I', blob)
    assert sig == 0xFAB11BAF and version == 29 and size % 8 == 0
    assert off + size <= len(blob) and pool + pool_size <= len(blob)
    rows = []
    for pos in range(off, off + size, 8):
        n, rel = struct.unpack_from('<II', blob, pos)
        assert rel + n <= pool_size
        rows.append(blob[pool + rel:pool + rel + n].decode('utf-8'))
    return (off, size, pool, pool_size), rows


def measure(line, glyphs, size, name='瑞希'):
    pen, right = 0.0, 0.0
    for c in line.replace('<pf>', name):
        g = glyphs[ord(c)]
        right = max(right, pen + g['vert']['x'] + g['vert']['width'])
        pen += g['advance']
    return max(pen, right) * size / 28


def ink_bounds(rows, glyphs, pitch, name='田田田田田'):
    top, bottom = [], []
    for i, row in enumerate(rows):
        for c in row.replace('<pf>', name):
            v = glyphs[ord(c)]['vert']
            top.append(i * pitch - v['y'] * 52 / 28)
            bottom.append(i * pitch - (v['y'] + v['height']) * 52 / 28)
    return min(top), max(bottom)


def preview(font, atlas, rows, target):
    label_font = ImageFont.truetype(str(ROOT / '_shared/fonts/Kannagi_candidates_20261205/SourceHanSansSC-Regular.otf'), 24)
    pitch = 69.62799781445094
    canvas = Image.new('RGB', (1360, 400 * len(rows)), '#ece6de')
    draw = ImageDraw.Draw(canvas)
    glyphs = {r['index']: r for r in font['m_CharacterRects']}
    for n, r in enumerate(rows):
        base_y = n * 400
        draw.text((25, base_y + 10), f"{r['script']} / {r['ordinal']}  原生字库静态排版（非游戏截图）", font=label_font, fill='#202020')
        top, bottom = ink_bounds(r['lines'], glyphs, pitch)
        draw.rectangle((35, base_y + 80, 35 + 1269.2, base_y + 80 + 207.72), fill='#fff9ef', outline='#bda88b', width=1)
        for line_no, line in enumerate(r['lines']):
            pen = 35.0
            baseline = base_y + 80 - top + line_no * pitch + 1
            for c in line.replace('<pf>', '田田田田田'):
                g, tile = decode(font, atlas, c)
                v = g['vert']
                if v['width'] and v['height']:
                    mask = tile.resize((max(1, round(v['width'] * 52 / 28)), max(1, round(-v['height'] * 52 / 28))), Image.Resampling.LANCZOS)
                    canvas.paste('#1e1e1e', (round(pen + v['x'] * 52 / 28), round(baseline - v['y'] * 52 / 28)), mask)
                pen += g['advance'] * 52 / 28
        draw.text((35, base_y + 310), '显示姓名按最长五字测量；保持52号、原有字距与行距。', font=label_font, fill='#404040')
    canvas.save(target)


def main():
    archive = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(load(WORK / 'release_build.json')['candidate'])
    generic_path = Path(r'INPUT_PATH')
    spec = importlib.util.spec_from_file_location('generic_zip_audit', generic_path)
    generic = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generic)
    general = generic.verify(archive, 'SHA256SUMS.txt', [''])
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        payloads = {name[len(PREFIX):]: z.read(name) for name in names if name.startswith(PREFIX)}
        assert set(payloads) == FILES
        assert all(name.startswith(PREFIX) for name in names if name.startswith('atmosphere/'))
        manifest = json.loads(z.read('patch-manifest.json'))
        assert manifest['runtime_tested'] is False and manifest['title_id'] == TITLE
        assert not any(name.lower().endswith(('.nsp', '.nca', '.tik', '.keys', '.ips', '.ips32', '.exe')) for name in names)
        for record in manifest['payloads']:
            raw = z.read(record['path'])
            assert digest(raw) == record['sha256'] and len(raw) == record['bytes']
        assert len(manifest['payloads']) == 4
    readback = WORK / 'final_zip_readback'
    readback.mkdir(exist_ok=True)
    for name, raw in payloads.items():
        path = readback / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    progress('候选包CRC、路径白名单、全部文件SHA-256和四项资源清单通过；正在直接解析包内字库与脚本。')
    env = framework(readback / 'Data/data.unity3d')
    font_obj, font, texture, atlas = font_image(env)
    assert atlas.size == (4096, 4096)
    td = texture.read_typetree()
    assert td['m_TextureFormat'] == 1 and td['m_StreamData']['size'] == 0
    glyphs = {g['index']: g for g in font['m_CharacterRects']}
    assert len(glyphs) == len(font['m_CharacterRects']) == 11629
    assert font['m_FontSize'] == 28 and 'Kannagi_ARPL_CN_Bold_20261206' in font['m_Name']
    assert font['m_FontNames'] == ['Kannagi_ARPL_CN_Bold_20261206']
    assert font['m_LineSpacing'] == 28.84000015258789
    expected_font = load(WORK / 'full_font_audit.json')
    for g in expected_font['glyphs']:
        real, tile = decode(font, atlas, g['character'])
        assert digest(tile.tobytes()) == g['pixels_sha256']
        assert real['vert'] == g['vert'] and real['advance'] == g['advance']
    approved = load(WORK / 'preview_v7_arpl_bold/文鼎PL简报宋_预览校验.json')
    for c, expected in approved['sample_pixels'].items():
        real, tile = decode(font, atlas, c)
        assert digest(tile.tobytes()) == expected
        assert real['advance'] == approved['glyph_metrics'][c]['advance']
        assert real['vert'] == approved['glyph_metrics'][c]['vert']
    base_root = WORK / 'baseline/atmosphere/contents' / TITLE / 'romfs'
    base_env = framework(base_root / 'Data/data.unity3d')
    before = {(o.assets_file.name, o.path_id): o for o in base_env.objects}
    after = {(o.assets_file.name, o.path_id): o for o in env.objects}
    assert set(before) == set(after)
    allowed = {(font_obj.assets_file.name, font_obj.path_id), (texture.assets_file.name, texture.path_id),
               ('resources.assets', 3194), ('resources.assets', 3336), ('resources.assets', 3665), ('resources.assets', 3999)}
    deltas = {k for k in before if before[k].get_raw_data() != after[k].get_raw_data()}
    assert deltas == allowed
    visible = set()
    consumers, popup = 0, []
    for key, obj in after.items():
        if obj.type.name != 'MonoBehaviour':
            continue
        d = obj.read_typetree()
        if 'm_FontData' in d:
            old = before[key].read_typetree()
            assert old['m_FontData'] == d['m_FontData']
            ptr = d['m_FontData']['m_Font']
            assert ptr['m_PathID'] == font_obj.path_id
            consumers += 1
            visible.update(d['m_Text'])
    assert consumers == 205
    body = after['level7', 739].read_typetree()['m_FontData']
    assert body['m_FontSize'] == 52 and body['m_HorizontalOverflow'] == 0 and body['m_VerticalOverflow'] == 0
    for key, expected in [(('resources.assets', 3194), '无名氏\u3000七子'),
                          (('resources.assets', 3336), '分辨率 640*960'),
                          (('resources.assets', 3665), '无名氏七子'), (('resources.assets', 3999), '无名氏七子')]:
        assert after[key].read_typetree()['m_Text'] == expected
    script_env = UnityPy.load(payloads['Data/StreamingAssets/ab_switch/script'])
    baseline_scripts = UnityPy.load(str(base_root / 'Data/StreamingAssets/ab_switch/script'))
    bs = {o.path_id: o for o in baseline_scripts.objects}
    actual_plan = {(r['script'], r['ordinal']): r for r in load(WORK / 'layout_final.json')}
    counts, row_counts = Counter(), Counter()
    max_width, max_height = 0.0, 0.0
    pitch = font['m_LineSpacing'] * 52 / 28 * body['m_LineSpacing']
    for obj in script_env.objects:
        assert obj.path_id in bs
        if obj.type.name != 'TextAsset':
            assert obj.get_raw_data() == bs[obj.path_id].get_raw_data()
            continue
        asset, base = obj.read(), bs[obj.path_id].read()
        assert asset.m_Name == base.m_Name
        if asset.m_Name.startswith('test'):
            assert asset.m_Script == base.m_Script
            counts['unchanged_test_assets'] += 1
            continue
        records, skeleton = text_records(asset.m_Script)
        old_records, old_skeleton = text_records(base.m_Script)
        assert skeleton == old_skeleton, asset.m_Name
        assert len(records) == len(old_records)
        for ordinal, ((kind, rows), (old_kind, old_rows)) in enumerate(zip(records, old_records)):
            assert kind == old_kind and ''.join(rows) == ''.join(old_rows)
            visible.update(''.join(rows).replace('<pf>', '瑞希田'))
            counts[kind] += 1
            if kind == 'dialogue':
                assert rows == actual_plan[asset.m_Name, ordinal]['lines']
                assert 1 <= len(rows) <= 3
                assert all(row and row[0] not in CLOSING for row in rows[1:])
                row_counts[len(rows)] += 1
                for row in rows:
                    w = max(measure(row, glyphs, 52, name) for name in ('瑞希', '田田田田田'))
                    assert w <= 1269.199951171875 + 1e-5, (asset.m_Name, ordinal, row, w)
                    max_width = max(max_width, w)
                top, bottom = ink_bounds(rows, glyphs, pitch)
                assert bottom - top <= 207.72003173828125 + 1e-5
                max_height = max(max_height, bottom - top)
                counts['changed_dialogue'] += rows != old_rows
        # Display names are separate from the real= cast lookup key.
        for match in re.finditer(r'^\s*@talk\s+name=(.*?)(?=\s+[a-zA-Z_]+=|;|$)', asset.m_Script, re.M):
            visible.update(match[1].replace('<pf>', '瑞希田'))
    assert counts['dialogue'] == 36676 and counts['choice'] == 138 and counts['changed_dialogue'] == 15165
    progress('包内36,676条对白与138条选项回读通过：正文和命令保持不变、最多三行、五字姓名不超宽，三行字形总高度在框内。')
    data = UnityPy.load(payloads['Data/StreamingAssets/ab_switch/data'])
    old_data = UnityPy.load(str(base_root / 'Data/StreamingAssets/ab_switch/data'))
    old_objects = {o.path_id: o for o in old_data.objects}
    tables, modifications = {}, []
    for obj in data.objects:
        old_obj = old_objects[obj.path_id]
        d, old = obj.read_typetree(), old_obj.read_typetree()
        if d.get('m_Name') == 'DataChapterLovePoint':
            inverse = copy.deepcopy(d)
            corrections = {'泽木\u3000宋太': '沢木\u3000宋太', '东云': '東雲'}
            for row in inverse['param']:
                if row['data1'] in corrections:
                    row['data1'] = corrections[row['data1']]
            assert inverse == old
            modifications.append(d['m_Name'])
        else:
            assert obj.get_raw_data() == old_obj.get_raw_data()
        if 'param' in d:
            tables[d['m_Name']] = d['param']
    assert modifications == ['DataChapterLovePoint']
    assert {r['data1'] for r in tables['DataChapterLovePoint']} == {r['data1'] for r in tables['DataChapterMain']}
    for name, rows in tables.items():
        if re.fullmatch(r'DataChapter[1-6]', name):
            fields = ['data1', 'data2']
        elif name in ('DataSpecialOmake', 'DataSpecialBgm', 'DataSpecialMovie', 'DataChapterMain'):
            fields = ['data1']
        elif name == 'DataGlobalValue':
            fields = ['data2']
        else:
            continue
        for row in rows:
            for field in fields:
                visible.update(row.get(field, ''))
    for x in (ROOT / '_shared/fonts/文鼎PL简报宋').glob('gbsn00lp.ttf'):
        assert file_sha(x) == approved['primary_sha256']
    metadata = payloads['Data/Managed/Metadata/global-metadata.dat']
    raw = (WORK / 'original/Data/Managed/Metadata/global-metadata.dat').read_bytes()
    h0, l0 = literals(raw)
    h1, l1 = literals(metadata)
    expected = {' -あらすじ-  \n': ' -剧情梗概-  \n', 'ゲームを終了しますか？': '是否退出游戏？',
                'タイトルに戻りますか？': '是否返回标题？', 'セーブ': '存档',
                '前の選択肢': '上一个选项', '次の選択肢': '下一个选项'}
    assert len(l0) == len(l1) == 7335
    inverse = bytearray(metadata[:len(raw)])
    inverse[16:24] = raw[16:24]
    n = 0
    for index, (x, y) in enumerate(zip(l0, l1)):
        if x in expected:
            assert y == expected[x]
            off = h0[0] + index * 8
            inverse[off:off + 8] = raw[off:off + 8]
            visible.update(y)
            n += 1
        else:
            assert x == y
    assert n == 6 and bytes(inverse) == raw
    visible.update('木南瑞希0123456789')
    required = {c for c in visible if ord(c) >= 32 and c not in '\ufeff\u200b' and not c.isspace()}
    for c in sorted(required):
        assert ord(c) in glyphs, repr(c)
        _, tile = decode(font, atlas, c)
        assert tile.getbbox(), ('empty visible glyph', c)
        assert not tile.getpixel((0, 0))
    # Manual copy/restore simulation uses isolated folders only, never a live game.
    deploy = WORK / 'isolated_overlay_verification'
    scenarios = []
    for scenario in ('original_resources', 'previous_layeredfs'):
        initial = {}
        for rel in FILES:
            if scenario == 'previous_layeredfs' and rel.endswith('global-metadata.dat'):
                continue
            p = (WORK / 'original' / rel) if scenario == 'original_resources' else (base_root / rel)
            initial[rel] = p.read_bytes()
        active, backup = deploy / scenario / 'active', deploy / scenario / 'backup'
        active.mkdir(parents=True, exist_ok=True)
        backup.mkdir(parents=True, exist_ok=True)
        for rel, value in initial.items():
            for folder in (active, backup):
                p = folder / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(value)
        for rel, value in payloads.items():
            p = active / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(value)
        assert all(file_sha(active / rel) == digest(value) for rel, value in payloads.items())
        for rel in FILES:
            p = active / rel
            if rel in initial:
                shutil.copyfile(backup / rel, p)
            else:
                # Keep removed overrides as test evidence instead of deleting them.
                destination = deploy / scenario / 'removed_override' / rel
                destination.parent.mkdir(parents=True, exist_ok=True)
                p.rename(destination)
        assert {p.relative_to(active).as_posix(): file_sha(p) for p in active.rglob('*') if p.is_file()} == {r: digest(v) for r, v in initial.items()}
        scenarios.append({'scenario': scenario, 'installed_payloads_verified': 4,
                          'restored_files': len(initial), 'backup_files_preserved': len(initial)})
    samples = [actual_plan[k] for k in [('km_t00_14', 2), ('sp_04_01', 116), ('sp_05_01', 189)]]
    preview(font, atlas, samples, REPORT / '最终字库排版静态抽检.png')
    intake = load(WORK / 'intake.json')
    assert file_sha(BASELINE) == intake['baseline']['sha256']
    assert file_sha(DATABASE) == intake['database']['sha256']
    result = {'archive': str(archive), 'bytes': archive.stat().st_size, 'sha256': file_sha(archive),
              'status': 'PASS', 'generic_zip_checks': general, 'runtime_payloads': sorted(FILES),
              'glyph_records_verified': len(glyphs), 'visible_nonblank_character_kinds_verified': len(required),
              'approved_sample_pixels_and_metrics_verified': len(approved['sample_pixels']),
              'unchanged_font_consumers': consumers, 'framework_changed_objects': [list(k) for k in sorted(deltas)],
              'dialogue_checks': dict(counts), 'row_counts': dict(row_counts),
              'max_measured_width': max_width, 'native_width': 1269.199951171875,
              'max_three_row_glyph_span': max_height, 'native_height': 207.72003173828125,
              'page_limit': 3, 'dynamic_name_limit': 5, 'body_text_and_control_skeleton_identical': True,
              'table_value_key_corrections_verified': 2, 'native_literal_supplements_verified': 6,
              'metadata_other_bytes_inverse_identical': True, 'isolated_copy_restore': scenarios,
              'old_release_and_database_hashes_unchanged': True, 'runtime_tested': False,
              'scope_limits': manifest['known_limits']}
    save(REPORT / '最终压缩包独立校验.json', result)
    save(WORK / 'release_verification.json', result)
    progress('最终压缩包独立校验通过：字库映射/样本像素、全量脚本、控制边界、界面补译、章节关联及两种隔离复制/还原场景均通过；未进行实机测试。')
    print(json.dumps({k: v for k, v in result.items() if k not in ('framework_changed_objects', 'scope_limits')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
