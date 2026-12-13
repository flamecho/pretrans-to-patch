"""Prepare original-budget glyph placement and actual-resource visual samples."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from dual_common import *
from copy import deepcopy
from PIL import Image, ImageDraw, ImageFont, ImageChops
import UnityPy
ROOT = W / 'alpha8'
OUT = ROOT / 'native8_samples'
CUTOFF = 4
SAMPLE = '春夏秋冬花月山水天地'
SENTENCE = '「千寻，差不多该走了吧……」'
EXTRA = '，。！？；：「」（）……——12345 ABCxyz'

def objects_at(path):
    env = UnityPy.load(str(path))
    return (env, {o.path_id: o for o in env.objects})

def read_alpha(objects, path):
    tree = objects[10].read_typetree()
    assert tree['m_TextureFormat'] == 1
    data = bytes(tree['image data'])
    stream = tree['m_StreamData']
    if stream['size']:
        data = Path(path).with_name(stream['path']).read_bytes()[stream['offset']:stream['offset'] + stream['size']]
    assert len(data) == tree['m_Width'] * tree['m_Height']
    return Image.frombytes('L', (tree['m_Width'], tree['m_Height']), data).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

def glyph_pixels(atlas, record):
    uv = record['uv']
    box = (round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height))
    return atlas.crop(box).transpose(Image.Transpose.ROTATE_90 if record['flipped'] else Image.Transpose.FLIP_TOP_BOTTOM)

def guarded_mask(mask):
    cleaned = mask.point([0 if v <= CUTOFF else v for v in range(256)])
    bounds = cleaned.getbbox()
    if bounds is None:
        return (Image.new('L', (3, 3)), [0, 0, 1, 1], True)
    inside = cleaned.crop(bounds)
    out = Image.new('L', (inside.width + 2, inside.height + 2))
    out.paste(inside, (1, 1))
    return (out, list(bounds), False)

def render_line(atlas, font, text, colored, background):
    records = {g['index']: g for g in font['m_CharacterRects']}
    width = round(sum((records[ord(c)]['advance'] for c in text))) + 24
    canvas = Image.new('RGBA', (width, 46), (*background, 255))
    for dx, dy, tint in [(-1, -1, (128, 128, 128, 192)), (1, 1, (200, 200, 200, 64)), (0, 0, (255, 255, 255, 255))]:
        pen = 12.0
        for c in text:
            record = records[ord(c)]
            bitmap = glyph_pixels(atlas, record)
            if colored:
                bitmap = Image.merge('RGBA', [band.point(lambda v, t=t: (v * t + 127) // 255) for band, t in zip(bitmap.split(), tint)])
            else:
                layer = Image.new('RGBA', bitmap.size, tint[:3] + (255,))
                layer.putalpha(bitmap.point(lambda v: (v * tint[3] + 127) // 255))
                bitmap = layer
            canvas.alpha_composite(bitmap, (round(pen + record['vert']['x']) + dx, 29 - round(record['vert']['y']) + dy))
            pen += record['advance']
    return canvas.convert('RGB')

def main():
    assert not (ROOT / 'alpha8-full-plan.json').exists(), 'Do not redo a completed preview.'
    OUT.mkdir(parents=True, exist_ok=True)
    log(_ptp_config.value('text_data_dadea7925d'))
    _, pre = objects_at(ROOT / 'preoutline/Media/resources.assets')
    oldfont = pre[4384].read_typetree()
    alpha = read_alpha(pre, ROOT / 'preoutline/Media/resources.assets')
    _, origmain = objects_at(ROOT / 'main_original/Media/resources.assets')
    _, origfan = objects_at(ROOT / 'fan_original/Media/resources.assets')
    mainfont = origmain[4384].read_typetree()
    fanfont = origfan[5670].read_typetree()
    native_main = {g['index']: g for g in mainfont['m_CharacterRects']}
    native_fan = {g['index']: g for g in fanfont['m_CharacterRects']}
    assert set(native_main) == set(native_fan) and len(native_main) == 8206
    assert {k: v['advance'] for k, v in native_main.items()} == {k: v['advance'] for k, v in native_fan.items()}
    entries = []
    masks = {}
    made_empty = []
    for old in oldfont['m_CharacterRects']:
        cp = old['index']
        mask = glyph_pixels(alpha, old)
        cleaned, bounds, empty = guarded_mask(mask)
        if empty and mask.getbbox() is not None:
            made_empty.append(cp)
        if empty:
            vertex = deepcopy(old['vert'])
            vertex.update(width=3.0, height=-3.0)
        else:
            vertex = dict(x=old['vert']['x'] + bounds[0] - 1, y=old['vert']['y'] - bounds[1] + 1, width=float(cleaned.width), height=float(-cleaned.height))
        advance = native_main[cp]['advance'] if cp in native_main else max(0.0, old['advance'] - 2.0)
        if chr(cp) in '…—―─' and cp not in native_main:
            advance = old['advance']
        assert cleaned.crop((0, 0, cleaned.width, 1)).getbbox() is None
        assert cleaned.crop((0, cleaned.height - 1, cleaned.width, cleaned.height)).getbbox() is None
        assert cleaned.crop((0, 0, 1, cleaned.height)).getbbox() is None
        assert cleaned.crop((cleaned.width - 1, 0, cleaned.width, cleaned.height)).getbbox() is None
        entry = dict(cp=cp, size=list(cleaned.size), source_alpha_sha256=sha(mask.tobytes()), cleaned_alpha_sha256=sha(cleaned.tobytes()), bounds=bounds, empty=empty, vert=vertex, advance=advance)
        entries.append(entry)
        masks[cp] = cleaned
    assert len(entries) == 14613 and (not made_empty)
    x = y = row = 0
    placements = {}
    for entry in sorted(entries, key=lambda e: (-e['size'][1], -e['size'][0], e['cp'])):
        width, height = entry['size']
        if x + width > 2048:
            x = 0
            y += row
            row = 0
        assert y + height <= 4096, (entry['cp'], y, height)
        placements[entry['cp']] = (x, y)
        entry['rect'] = [x, y, width, height]
        entry['glyph'] = dict(index=entry['cp'], uv=dict(x=x / 2048, y=1 - y / 4096, width=width / 2048, height=-height / 4096), vert=entry['vert'], advance=entry['advance'], flipped=False)
        x += width
        row = max(row, height)
    used = y + row
    selected = {ord(c) for c in SAMPLE + SENTENCE + EXTRA}
    assert selected <= masks.keys()
    preview_atlas = Image.new('L', (2048, 4096))
    for cp in selected:
        preview_atlas.paste(masks[cp].transpose(Image.Transpose.FLIP_TOP_BOTTOM), placements[cp])
    sample_records = [entry['glyph'] for entry in entries if entry['cp'] in selected]
    for title, fontid in [('main', 4384), ('fan', 5670)]:
        source_path = ROOT / (title + '_original') / 'Media/resources.assets'
        env, objects = objects_at(source_path)
        before = {pid: sha(o.get_raw_data()) for pid, o in objects.items()}
        ft = objects[fontid].read_typetree()
        ft['m_CharacterRects'] = sample_records
        objects[fontid].save_typetree(ft)
        media = OUT / title / 'Media'
        if (media / 'resources.assets').exists():
            assert (media / 'resources.assets.resS').read_bytes() == preview_atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
            _, existing = objects_at(media / 'resources.assets')
            assert existing[fontid].read_typetree() == ft
        else:
            assert not media.exists(), 'Inspect an uncertain partial preview before writing.'
            media.mkdir(parents=True)
            (media / 'resources.assets.resS').write_bytes(preview_atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes())
            (media / 'resources.assets').write_bytes(objects[fontid].assets_file.save())
        _, actual = objects_at(media / 'resources.assets')
        assert actual[10].get_raw_data() == objects[10].get_raw_data()
        assert actual[9].get_raw_data() == objects[9].get_raw_data()
        differences = [pid for pid in sorted(actual) if sha(actual[pid].get_raw_data()) != before[pid]]
        assert differences == [fontid]
        decoded = read_alpha(actual, media / 'resources.assets')
        for g in actual[fontid].read_typetree()['m_CharacterRects']:
            assert glyph_pixels(decoded, g).tobytes() == masks[g['index']].tobytes()
    current_env = UnityPy.load(str(W / 'main_v022/Media/resources.assets'))
    current = {o.path_id: o for o in current_env.objects}
    currentfont = current[4384].read_typetree()
    currentatlas = raw_rgba(current[10].read_typetree(), (W / 'main_v022/Media/resources.assets.resS').read_bytes())
    originalalpha = read_alpha(origmain, ROOT / 'main_original/Media/resources.assets')
    samplefont = deepcopy(mainfont)
    samplefont['m_CharacterRects'] = sample_records
    canvas = Image.new('RGB', (1600, 1130), 'white')
    draw = ImageDraw.Draw(canvas)
    labelfont = ImageFont.truetype(_ptp_config.value('input_8b05b6b607'), 21)
    small = ImageFont.truetype(_ptp_config.value('input_8b05b6b607'), 17)
    draw.text((24, 15), '两部共用方案：恢复原版 Alpha8 / 2048×4096 / 外置 8 MiB', font=labelfont, fill=(25, 30, 36))
    draw.text((24, 50), '保留14,613字形与原字号；原8206字符恢复原步长，清除≤4/255极淡边缘；不再烘焙连续灰描边。', font=small, fill=(65, 65, 70))
    for row, (name, atlas, font, colored) in enumerate([('原版日文字库：原生材质＋阴影 / 8 MiB', originalalpha, mainfont, False), ('此前汉化：连续灰描边 / 全角步长24 / 64 MiB', currentatlas, currentfont, True), ('Alpha8候选：原版材质＋阴影 / 原步长22 / 8 MiB', preview_atlas, samplefont, False)]):
        y = 100 + row * 258
        draw.text((24, y), name, font=labelfont, fill=(25, 30, 36))
        for col, bg in enumerate([(240, 234, 217), (38, 43, 50), (255, 255, 255)]):
            x = 24 + col * 520
            picture = render_line(atlas, font, SAMPLE, colored, bg)
            canvas.paste(picture, (x, y + 42))
            canvas.paste(picture.resize((picture.width * 2, picture.height * 2), Image.Resampling.NEAREST), (x, y + 92))
            if row > 0:
                sentence = render_line(atlas, font, SENTENCE, colored, bg)
                canvas.paste(sentence, (x, y + 192))
    draw.text((24, 895), 'Alpha8候选标点与半角字符：', font=labelfont, fill=(25, 30, 36))
    punctuation = render_line(preview_atlas, samplefont, EXTRA, False, (240, 234, 217))
    canvas.paste(punctuation, (24, 934))
    draw.text((24, 1010), '小样已写入两作各自的原生资源并回读；原版Texture10与Material9逐字节一致。', font=small, fill=(65, 65, 70))
    draw.text((24, 1041), '三种背景为CPU静态合成，不是实机截图；原生阴影比此前烘焙的连续灰描边更轻。', font=small, fill=(65, 65, 70))
    draw.text((24, 1072), '完整装箱容量核验通过；全量补丁、实际GPU效果与存档问题仍需后续核验。', font=small, fill=(65, 65, 70))
    picture = DOC / 'Alpha8_原版8MiB方案_实际字库三方对照.png'
    canvas.save(picture)
    plan = dict(status='PASS_FULL_REPERTOIRE_PACKING_AND_NATIVE_SAMPLE_READBACK', width=2048, height=4096, bytes=8388608, used_height=used, glyphs=len(entries), cutoff=CUTOFF, max_removed_opacity_percent=100 * CUTOFF / 255, newly_blank_glyphs=made_empty, native_8206_advances_restored=True, added_glyph_advance_rule='Accepted 22pt-normalized advance without earlier +2 tracking', original_texture_object_and_material_object_raw_identical_in_both_samples=True, requires_no_new_shader_or_native_code=True, preview=str(picture), runtime_tested=False, sample_only_not_for_installation=True, entries=entries)
    save(ROOT / 'alpha8-full-plan.json', plan)
    save(DOC / 'Alpha8_8MiB小样与容量核验.json', {k: v for k, v in plan.items() if k != 'entries'})
    log(f'原版8MiB方案小样回读通过：14613字形全部装入2048×4096，使用高度{used}；无新增空白字形，两作Texture10/Material9均与原版原始字节相同。三背景实际字库对照已生成，尚无新Alpha8成品/安装。')
    print(json.dumps({k: v for k, v in plan.items() if k != 'entries'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
