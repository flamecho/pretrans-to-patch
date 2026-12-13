"""Small native sample only: new genuine Mincho face needs a user decision."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_acd9fb83ee as _ptp_config
from collections import defaultdict
from io import BytesIO
import copy, hashlib, json, re, shutil, zipfile
from pathlib import Path
from continue_intake import W, ROOT, PATCH, PREFIX, save, sha, file_sha, progress
from fontTools.ttLib import TTFont
from fontTools import subset
from fontTools.pens.boundsPen import BoundsPen
from PIL import Image, ImageDraw, ImageFont
import freetype
import UnityPy
OUT = W.parents[1] / 'outputs/makai_temptation_ns'
PREVIOUS = W.parent / 'makai_captivation_ns_20261207'
SAMPLE = '永夜魔界王子心之物語'
PUNCT = '「夜の魔界、王子と共に……」0123'
SHARED = Path(_ptp_config.value('input_5d962468f3'))
SERIF = SHARED / 'SourceHanSerifSC-SemiBold.otf'
ACCEPTED = PREVIOUS / 'final_font_data'
MAP = {'FOT-NewRodinPro-L': 'Normal350', 'FOT-NewRodinPro-M': 'Regular', 'FOT-NewRodinPro-B': 'ExtraBold', 'FOT-NewRodinPro-EB': 'Heavy900'}

def corpus():
    required = set()

    def collect(s):
        s = re.sub('/[a-z_]+/|</?(?:color|b|i|size|material)[^>]*>', '', s)
        required.update((c for c in s if c.isprintable() and (not c.isspace())))
    for line in (W / 'reviewed_text_frozen.jsonl').read_text('utf8').splitlines():
        collect(json.loads(line)['target'])
    for r in json.loads((W / 'ui_baseline_review.json').read_text('utf8')):
        collect(r['current'])
    ledger = json.loads((W / 'supplement_ledger.json').read_text('utf8'))
    edits = {(r['member'], r['row'], r['field']): r['target'] for r in ledger['csv']}
    with zipfile.ZipFile(PATCH) as z:
        for file, columns in [('localize.csv', [1]), ('localize_name.csv', [1]), ('album_data.csv', [1, 3, 5])]:
            member = 'Data/StreamingAssets/' + file
            raw = z.read(PREFIX + member) if PREFIX + member in z.namelist() else (ROOT / member).read_bytes()
            for i, line in enumerate(raw.decode('utf-8-sig').splitlines()[1:], 2):
                cells = line.split(',')
                for j in columns:
                    collect(edits.get((member, i, j), cells[j]))
    for r in json.loads((W / 'metadata_japanese_xrefs.json').read_text('utf8')):
        if r['source'] != r['current'] or r['source'] == '保存中':
            collect(r['current'])
    for r in ledger['metadata']:
        collect(r['target'])
    assert '�' not in required
    save(W / 'preview_required_characters.json', dict(required=''.join(sorted(required)), required_count=len(required), scope='Current reviewed fixed Japanese-entry visible text, UI, full locale tables and visible native supplements; not arbitrary Unicode names.'))
    return required

def tiny_serif():
    font = TTFont(SERIF)
    options = subset.Options()
    options.notdef_glyph = True
    options.recalc_timestamp = False
    tool = subset.Subsetter(options=options)
    tool.populate(text=SAMPLE + PUNCT + '你与我，在月光下再次相遇。！？0123456789AZ')
    tool.subset(font)
    for i, text in [(1, 'Makai Serif SC Preview'), (2, 'SemiBold'), (3, 'MakaiSerifSCPreview-SemiBold'), (4, 'Makai Serif SC Preview SemiBold'), (6, 'MakaiSerifSCPreview-SemiBold'), (16, 'Makai Serif SC Preview'), (17, 'SemiBold')]:
        for platform, enc, language in [(3, 1, 1033), (1, 0, 0)]:
            font['name'].setName(text, i, platform, enc, language)
    if 'CFF ' in font:
        cff = font['CFF '].cff
        cff.fontNames = ['MakaiSerifSCPreview-SemiBold']
        top = cff.topDictIndex[0]
        top.FamilyName = 'Makai Serif SC Preview'
        top.FullName = 'Makai Serif SC Preview SemiBold'
    output = BytesIO()
    font.save(output)
    return output.getvalue()

def write_native_sample(label, data):
    member = 'Data/StreamingAssets/prefab/advui.jp'
    env = UnityPy.load(str(ROOT / member))
    source = {(o.assets_file.name, o.path_id): sha(o.get_raw_data()) for o in env.objects}
    changed = {}
    before = {}
    for o in env.objects:
        if o.type.name != 'Font':
            continue
        t = o.read_typetree()
        if t['m_Name'] == 'FOT-TsukuMinPro-D':
            key = (o.assets_file.name, o.path_id)
            before[key] = copy.deepcopy(t)
            t['m_FontData'] = data
            o.save_typetree(t)
            changed[key] = True
    assert len(changed) == 1
    dest = W / ('font_preview_' + label) / member
    assert not dest.exists()
    dest.parent.mkdir(parents=True)
    dest.write_bytes(env.file.save(packer='lz4'))
    native = None
    seen = set()
    for o in UnityPy.load(str(dest)).objects:
        key = (o.assets_file.name, o.path_id)
        seen.add(key)
        if key in changed:
            t = o.read_typetree()
            native = bytes(t.pop('m_FontData'))
            old = before[key]
            old.pop('m_FontData')
            assert t == old
            assert native == data
        else:
            assert sha(o.get_raw_data()) == source[key]
    assert seen == set(source) and native is not None
    return (native, dict(path=str(dest), member=member, sha256=file_sha(dest), font_sha256=sha(native), font_only_change=True))

def check_font(path, required, allow_missing=False):
    font = TTFont(path)
    cmap = font.getBestCmap()
    missing = [c for c in required if ord(c) not in cmap]
    if not allow_missing:
        assert not missing, (path, missing)
    glyphset = font.getGlyphSet()
    empty = []
    for c in required:
        if ord(c) not in cmap:
            continue
        pen = BoundsPen(glyphset)
        glyphset[cmap[ord(c)]].draw(pen)
        if pen.bounds is None:
            empty.append(c)
    assert not empty, (path, empty)
    return dict(path=str(path), bytes=path.stat().st_size, sha256=file_sha(path), family=font['name'].getDebugName(1), weight=font['OS/2'].usWeightClass, required_count=len(required), missing=missing, empty=[], cmap_characters=len(cmap))

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    required = corpus()
    inventory = json.loads((W / 'original_font_and_ui_inventory.json').read_text('utf8'))
    original = {r['name']: Path(r['extracted']).read_bytes() for r in inventory['fonts'] if r['bytes']}
    assert len(inventory['fonts']) == 31 and set(original) == set(MAP) | {'FOT-TsukuMinPro-D'}
    old = json.loads((W.parent / 'makai_adoration_ns_20261207/original_font_and_ui_inventory.json').read_text('utf8'))
    old_faces = {r['name']: r['sha256'] for r in old['fonts'] if r['bytes']}
    assert all((sha(original[name]) == old_faces[name] for name in MAP))
    cached = json.loads((SHARED / 'Hoshioji_Seigan_来源核验_20261207.json').read_text('utf8'))
    record = next((r for r in cached['records'] if r['weight'] == 'SemiBold'))
    assert file_sha(SERIF) == record['sha256']
    blob = hashlib.sha1(b'blob ' + str(SERIF.stat().st_size).encode() + b'\x00' + SERIF.read_bytes()).hexdigest()
    assert blob == record['expected_git_blob']
    coverage = []
    for path in [SERIF] + [ACCEPTED / (label + '.ttf') for label in ['Regular', 'Normal350', 'ExtraBold', 'Heavy900']]:
        progress('正在核对候选字体固定字集覆盖及非空轮廓：' + path.name)
        coverage.append(check_font(path, required, allow_missing=path.parent == ACCEPTED))
    full_sources = json.loads((W.parent / 'makai_adoration_ns_20261207/candidate_font_sources.json').read_text('utf8'))
    regular = Path(next((r['path'] for r in full_sources['candidates'] if r['label'] == 'Regular')))
    full_sans_coverage = check_font(regular, required)
    subset_missing = sorted(set((c for r in coverage for c in r['missing'])))
    assert subset_missing == ['卻', '裡']
    a, proof_a = write_native_sample('A_serif', tiny_serif())
    b, proof_b = write_native_sample('B_sans', (ACCEPTED / 'Regular.ttf').read_bytes())
    for label, data in [('A', a), ('B', b)]:
        face = freetype.Face(BytesIO(data))
        face.set_pixel_sizes(0, 32)
        for c in SAMPLE + PUNCT:
            assert face.get_char_index(ord(c))
            face.load_char(c, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_AUTOHINT)
            assert any(face.glyph.bitmap.buffer), (label, c)
    heading = ImageFont.truetype(ACCEPTED / 'Regular.ttf', 26)
    caption = ImageFont.truetype(ACCEPTED / 'Regular.ttf', 20)
    image = Image.new('RGB', (1400, 850), '#f3f5f7')
    d = ImageDraw.Draw(image)
    d.text((30, 20), '《誘惑の口づけ》正文实际字体 · 十字对比', font=heading, fill='#243449')
    d.text((30, 64), '同一组十字：' + SAMPLE + ' ｜原生32px；右侧为同一像素的2倍放大', font=caption, fill='#4e6175')
    cases = [('原版：实际内嵌筑紫明朝 D（不同于前两作的系统回退）', original['FOT-TsukuMinPro-D']), ('A：思源宋体 SC SemiBold 600 · 保留本作原版明朝风格', a), ('B：思源黑体 SC 400 · 与已验收前两作保持相同黑体方案', b)]
    for i, (label, data) in enumerate(cases):
        y = 110 + 222 * i
        d.rounded_rectangle((24, y, 1376, y + 205), radius=8, fill='white', outline='#ccd5df')
        d.text((42, y + 14), label, font=caption, fill='#243449')
        font = ImageFont.truetype(BytesIO(data), 32)
        d.text((46, y + 98), SAMPLE, font=font, anchor='ls', fill='#323232')
        tile = Image.new('RGB', (365, 66), 'white')
        td = ImageDraw.Draw(tile)
        td.text((6, 46), SAMPLE, font=font, anchor='ls', fill='#323232')
        image.paste(tile.resize((730, 132), Image.Resampling.NEAREST), (600, y + 48))
        d.text((46, y + 153), PUNCT, font=ImageFont.truetype(BytesIO(data), 24), anchor='ls', fill='#323232')
    d.text((30, 797), f'两方案字体源均覆盖{len(required)}个固定可见字符；黑体正式子集将补入“卻、裡”，保留冻结措辞。', font=caption, fill='#4e6175')
    d.text((30, 824), 'CPU静态字体预览，非游戏截图。尚未制作完整新字库或正式补丁，等待确认。', font=caption, fill='#4e6175')
    preview = OUT / '正文十字字体对比_A宋体_B黑体.png'
    assert not preview.exists()
    image.save(preview)
    image2 = Image.new('RGB', (1400, 750), '#f3f5f7')
    dd = ImageDraw.Draw(image2)
    dd.text((30, 20), '新罗丹四组：原版 → 已验收思源黑体方案', font=heading, fill='#243449')
    for i, (name, label) in enumerate(MAP.items()):
        y = 80 + 160 * i
        dd.rounded_rectangle((24, y, 1376, y + 145), radius=8, fill='white', outline='#ccd5df')
        dd.text((42, y + 12), '原版 ' + name, font=caption, fill='#243449')
        weight = next((r['weight'] for r in coverage if Path(r['path']).stem == label))
        dd.text((740, y + 12), f'沿用方案：思源黑体 SC {weight}', font=caption, fill='#243449')
        for x, data in [(46, original[name]), (744, (ACCEPTED / (label + '.ttf')).read_bytes())]:
            dd.text((x, y + 91), SAMPLE, font=ImageFont.truetype(BytesIO(data), 32), anchor='ls', fill='#323232')
    image2.save(OUT / '新罗丹四组字体沿用核对.png')
    report = dict(title='[NS-JP]魔界王子と魅惑のナイトメア ～誘惑の口づけ～', font_approval_pending=True, distinction='Primary 32px MainText, 24px nameplate and 30px choices really reference embedded FOT-TsukuMinPro-D. Sibling empty Font objects instead used system fallback.', fixed_visible_characters=len(required), candidate_A=dict(family='Source Han Serif SC', weight=600, source=record, verified_git_blob=blob, native_sample=proof_a), candidate_B=dict(family='Makai Sans SC / Source Han Sans SC', weight=400, prior_user_accepted_design=True, native_sample=proof_b), original_sans_hashes_match_accepted_siblings=True, unchanged_sans_mapping=MAP, coverage=coverage, full_sans_source_coverage=full_sans_coverage, prior_sans_subset_missing_to_add_after_approval=subset_missing, preview=str(preview), preview_sha256=sha(preview.read_bytes()), license_path=str(SHARED / 'LICENSE.txt'), license='Existing shared OFL-1.1 download retained with provenance; verified file and Git blob hashes; no fresh download claimed.', source_fully_covers_fixed_text=True, arbitrary_unicode_names_not_promised=True, full_font_bake_performed=False, formal_patch_built=False, game_or_emulator_launched=False, runtime_tested=False)
    save(W / 'font_preview_decision.json', report)
    save(OUT / '字体来源与覆盖核验.json', report)
    state = json.loads((W / 'project_state.json').read_text('utf8'))
    state.update(phase='awaiting_primary_font_choice', font_confirmation_pending=True, font_preview=str(preview), formal_patch_built=False, text_supplement_frozen=True, runtime_tested=False, remaining=['User chooses A serif or B accepted sans for genuine Mincho face', 'Final fonts, semantic wrapping, sealed verification, delivery and Eden install'])
    save(W / 'project_state.json', state)
    progress(f'本作十字字体对比已从写入的原生样本回读完成：A思源宋体600/B沿用黑体400；两方案均覆盖{len(required)}字符。新罗丹四组源字节与已验收方案一致。正式补丁及Eden安装待用户确认新增明朝对应方案。')
    print(preview)
if __name__ == '__main__':
    main()
