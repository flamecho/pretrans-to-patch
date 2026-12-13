"""Patch Kannagi no Mori scripts and its real static font atlas; preserve commands."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
import math
import re
import sqlite3
import unicodedata
import zipfile
import UnityPy
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

def canonical(s):
    if s == '「……そういえば、さっきはすごく怯えてたみたいだったけど、どうしてか理由を聞いてもいい？」」':
        s = s[:-1]
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', s.replace('<pf>', '瑞希')))

def tables(path):
    exact, norm = (defaultdict(set), defaultdict(set))
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
        for source, mt, origin in db.execute('select source,machineTrans,origin from artificialtrans'):
            tr = json.loads(mt or '{}').get('rengong')
            if not isinstance(tr, str) or not tr.strip():
                continue
            for key in {source, origin} - {None, ''}:
                exact[key].add(tr)
                norm[canonical(key)].add(tr)
    return (exact, norm)

def translated(s, db):
    vals = db[0].get(s) or db[1].get(canonical(s))
    if not vals or len(vals) != 1:
        return None
    tr, = vals
    if '<pf>' in s:
        tr = tr.replace('瑞希', '<pf>')
    if any((ch in tr for ch in '\r\n\x00')):
        return None
    return tr

def patch_script(text, db, counts, unmatched, name):
    lines = text.splitlines(keepends=True)
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        st = line.strip()
        out.append(line)
        i += 1
        if st.startswith('@talk'):
            start = i
            body = []
            while i < len(lines) and (not lines[i].strip().startswith('@')):
                if lines[i].strip() and (not lines[i].strip().startswith(';')):
                    body.append(lines[i].rstrip('\r\n'))
                i += 1
            old = ''.join(body)
            if not old:
                out.extend(lines[start:i])
                continue
            counts['dialogue'] += 1
            tr = translated(old, db)
            if tr is None:
                counts['unmatched_dialogue'] += 1
                unmatched.append({'file': name, 'line': start, 'source': old})
                out.extend(lines[start:i])
            else:
                counts['matched_dialogue'] += 1
                if tr != old:
                    counts['changed_dialogue'] += 1
                out.append(tr + '\r\n')
                out.extend((x for x in lines[start:i] if x.strip().startswith(';')))
        elif re.match('@choice\\b', st):
            m = re.search('(?<=text=)(.*?)(?=\\s+file=|[\\r\\n]*$)', line)
            if not m:
                continue
            counts['choices'] += 1
            old = m[0]
            tr = translated(old, db)
            if tr is None:
                legacy = re.search('(?<=text=)(.*?)(?= file=|[\\r\\n]*$)', line)
                if legacy and legacy[0] != old:
                    tr = translated(legacy[0], db)
            if tr is None:
                counts['unmatched_choices'] += 1
                unmatched.append({'file': name, 'line': i, 'source': old})
            else:
                counts['matched_choices'] += 1
                out[-1] = line[:m.start()] + tr + line[m.end():]
    result = ''.join(out)
    control = lambda s: [x for x in s.splitlines() if x.strip().startswith(('@', '*')) and (not re.match('\\s*@choice\\b', x))]
    assert control(result) == control(text), name
    return result

def font_atlas(bundle, font_path, chars, output_path=None):
    env = UnityPy.load(str(bundle))
    fonts = [o for o in env.objects if o.type.name == 'Font']
    assert len(fonts) == 1
    obj = fonts[0]
    d = obj.read_typetree()
    texture = obj.assets_file.objects[d['m_Texture']['m_PathID']]
    with TTFont(font_path) as ft:
        cmap = set(ft.getBestCmap())
    old = {g['index']: g for g in d['m_CharacterRects']}
    chars = {c for c in chars if c >= 32 and c != 65279}
    missing = chars - cmap - set(old)
    if missing:
        raise ValueError('Font cannot display: ' + repr(''.join(map(chr, sorted(missing)))))
    codes = sorted(set(old) | {c for c in chars if c >= 32})
    width, cellw, cellh = (4096, 36, 38)
    cols = width // cellw
    height = 1 << math.ceil(math.log2(math.ceil(len(codes) / cols) * cellh))
    assert height <= 4096, (len(codes), height)
    image = Image.new('L', (width, height))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(font_path), 28)
    original_image = texture.read().image.getchannel('A')
    glyphs = []
    for i, code in enumerate(codes):
        x, y = (i % cols * cellw, i // cols * cellh)
        advance = old.get(code, {}).get('advance', 28.0 if unicodedata.east_asian_width(chr(code)) in ('F', 'W', 'A') else 14.0)
        if code in cmap:
            tile = Image.new('L', (cellw, cellh))
            ImageDraw.Draw(tile).text((2, 28), chr(code), font=font, fill=255, anchor='ls')
            bounds = tile.getbbox()
            if bounds:
                cut = tile.crop(bounds)
                image.paste(cut.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
                rectw, recth = cut.size
                vert = {'x': float(bounds[0] - 2), 'y': float(28 - bounds[1]), 'width': float(rectw), 'height': -float(recth)}
            else:
                rectw, recth = (1, 1)
                vert = {'x': 0.0, 'y': 0.0, 'width': 0.0, 'height': 0.0}
            flipped = False
        else:
            g = old[code]
            uv = g['uv']
            ow, oh = original_image.size
            box = (round(uv['x'] * ow), round((1 - uv['y']) * oh), round((uv['x'] + uv['width']) * ow), round((1 - uv['y'] - uv['height']) * oh))
            cut = original_image.crop(box)
            assert cut.width <= cellw and cut.height <= cellh, (code, cut.size)
            image.paste(cut, (x, y))
            vert = dict(g['vert'])
            rectw, recth = cut.size
            flipped = g['flipped']
        glyphs.append({'index': code, 'uv': {'x': x / width, 'y': 1 - y / height, 'width': rectw / width, 'height': -recth / height}, 'vert': vert, 'advance': advance, 'flipped': flipped})
    td = texture.read_typetree()
    from UnityPy.export.Texture2DConverter import image_to_texture2d
    rgba = Image.new('RGBA', image.size, (255, 255, 255, 255))
    rgba.putalpha(image)
    encoded, fmt = image_to_texture2d(rgba, 1, texture.platform, td.get('m_PlatformBlob'))
    td.update({'m_Width': width, 'm_Height': height, 'm_CompleteImageSize': len(encoded), 'm_TextureFormat': int(fmt), 'm_MipCount': 1, 'image data': encoded, 'm_StreamData': {'offset': 0, 'size': 0, 'path': ''}})
    texture.save_typetree(td)
    d.update({'m_Name': 'Kannagi WenKai Atlas', 'm_CharacterRects': glyphs, 'm_FontNames': ['Kannagi WenKai Atlas'], 'm_KerningValues': []})
    obj.save_typetree(d)
    packed = next(iter(env.files.values())).save(packer='original')
    (output_path or bundle.parent / 'font_rebuilt.unity3d').write_bytes(packed)
    reloaded = UnityPy.load(packed)
    f, = [o for o in reloaded.objects if o.type.name == 'Font']
    fd = f.read_typetree()
    assert {g['index'] for g in fd['m_CharacterRects']} >= chars - set(range(32))
    tx = f.assets_file.objects[fd['m_Texture']['m_PathID']].read()
    assert tx.image.size == (width, height)
    actual_alpha = tx.image.getchannel('A')
    if actual_alpha.tobytes() != image.tobytes():
        print('ATLAS_DIAGNOSTIC', actual_alpha.getextrema(), image.getextrema(), actual_alpha.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes() == image.tobytes(), len(tx.image_data), td['m_StreamData'])
        assert actual_alpha.tobytes() == image.tobytes()
    for code in (ord('A'), ord('あ'), ord('不'), ord('，'), ord('。')):
        g = next((v for v in fd['m_CharacterRects'] if v['index'] == code))
        uv = g['uv']
        left = round(uv['x'] * width)
        top = round((1 - uv['y']) * height)
        right = round((uv['x'] + uv['width']) * width)
        bottom = round((1 - uv['y'] - uv['height']) * height)
        sampled = actual_alpha.crop((left, top, right, bottom)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        expected = Image.new('L', (cellw, cellh))
        ImageDraw.Draw(expected).text((2, 28), chr(code), font=font, fill=255, anchor='ls')
        expected = expected.crop(expected.getbbox())
        assert sampled.tobytes() == expected.tobytes(), ('native negative-height UV orientation', code)
    return (packed, {'glyphs': len(codes), 'atlas_width': width, 'atlas_height': height, 'missing_glyphs': [], 'embedded_alpha8': True, 'native_uv_orientation': 'matched original unrotated negative-height CharacterInfo rectangles', 'retained_special_glyph_rotation_flags': True, 'glyph_rectangles': 'tight ink bounds; padding excluded from native text bounds'})

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('root', type=Path)
    ap.add_argument('font', type=Path)
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    db = tables(next((args.root / 'db').glob('*.sqlite')))
    env = UnityPy.load(str(args.root / 'script'))
    counts = Counter()
    unmatched = []
    chars = set()
    expected = {}
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        a = obj.read()
        new = a.m_Script if a.m_Name.startswith('test') else patch_script(a.m_Script, db, counts, unmatched, a.m_Name)
        chars.update(map(ord, new.replace('<pf>', '瑞希')))
        if new != a.m_Script:
            a.m_Script = new
            a.save()
        expected[obj.path_id] = new
    script = next(iter(env.files.values())).save(packer='original')
    check = UnityPy.load(script)
    actual = {o.path_id: o.read().m_Script for o in check.objects if o.type.name == 'TextAsset'}
    assert expected == actual
    assert counts['choices'] == 138
    atlas, font_report = font_atlas(args.root / 'data.unity3d', args.font, chars)
    payload = {'Data/StreamingAssets/ab_switch/script': script, 'Data/data.unity3d': atlas}
    report = {'title_id': '0100B5801D7CE000', 'version': '0.1.0', 'counts': dict(counts), 'font': font_report, 'unmatched': unmatched, 'runtime_tested': False, 'scope': '剧情与文字选项；保持姓名宏；系统菜单及图片未汉化'}
    prefix = 'atmosphere/contents/0100B5801D7CE000/romfs/'
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, blob in payload.items():
            z.writestr(prefix + name, blob)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2))
        z.writestr('安装说明.txt', _ptp_config.value('text_data_511e194c72'))
        z.writestr('SHA256SUMS.txt', ''.join((hashlib.sha256(b).hexdigest() + '  ' + prefix + n + '\n' for n, b in payload.items())))
        z.write(args.font.with_name('OFL.txt'), '霞鹜文楷_OFL.txt')
    with zipfile.ZipFile(args.output) as z:
        assert z.testzip() is None
    (args.root / 'patch_summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'counts': dict(counts), 'font': font_report, 'output': str(args.output)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
