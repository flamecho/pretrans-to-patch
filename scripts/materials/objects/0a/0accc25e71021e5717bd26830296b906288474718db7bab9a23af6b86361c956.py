"""Reuse the expressly requested accepted design after exact source-face comparison."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
from io import BytesIO
import importlib.util
import json
from pathlib import Path
import re
import shutil
from continue_intake import W, ROOT, save, sha, progress
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
import UnityPy
OLD = W.parent / 'makai_adoration_ns_20261207'
OUT = W.parents[1] / 'outputs/makai_captivation_ns'
SAMPLE = '永夜魔界王子心之物語'
LABELS = {'FOT-NewRodinPro-L': 'Normal350', 'FOT-NewRodinPro-M': 'Regular', 'FOT-NewRodinPro-B': 'ExtraBold', 'FOT-NewRodinPro-EB': 'Heavy900'}

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    old = json.loads((OLD / 'original_font_and_ui_inventory.json').read_text('utf8'))
    new = json.loads((W / 'original_font_and_ui_inventory.json').read_text('utf8'))

    def signature(inv):
        return Counter(((r['name'], r['bytes'], r['sha256'], r['native_size'], r['default_style']) for r in inv['fonts']))
    assert signature(old) == signature(new), 'Different original face design needs fresh approval.'
    bindings = json.loads((W / 'font_binding_review.json').read_text('utf8'))
    assert all((r['font_names'] == ['Switch_Font_STD'] for r in bindings if not r['fontdata_bytes']))
    for r in new['texts']:
        if r.get('game_object_name') in {'MainText', 'NarrationText'} and r.get('font_data', {}).get('m_FontSize') == 32:
            assert r['rect_transform']['m_SizeDelta']['x'] in {550, 850}
    acceptance = json.loads((OLD.parents[1] / 'outputs/makai_adoration_ns/用户验收记录_20261207.json').read_text('utf8'))
    assert acceptance['user_reported_accepted']
    required = set()

    def collect(text):
        text = re.sub('/[a-z_]+/|</?(?:color|b|i|size|material)[^>]*>', '', text)
        required.update((c for c in text if c.isprintable() and (not c.isspace())))
    for line in (W / 'reviewed_text_frozen.jsonl').read_text('utf8').splitlines():
        collect(json.loads(line)['target'])
    for r in json.loads((W / 'ui_baseline_review.json').read_text('utf8')):
        collect(r['current'])
    ledger = json.loads((W / 'supplement_ledger.json').read_text('utf8'))
    for group in [ledger['csv'], ledger['metadata']]:
        for r in group:
            collect(r['target'])
    assert '�' not in required, 'Do not put replacement characters into a release.'
    previous_fonts = json.loads((OLD / 'full_font_bake_audit.json').read_text('utf8'))['fonts']
    previous = {r['label']: r for r in previous_fonts}
    oldmap = set(TTFont(previous['Regular']['path']).getBestCmap())
    wanted = oldmap | {ord(c) for c in required}
    missing = {ord(c) for c in required} - oldmap
    source = json.loads((OLD / 'candidate_font_sources.json').read_text('utf8'))
    src = {r['label']: Path(r['path']) for r in source['candidates']}
    variable = src['Regular'].parent / 'SourceHanSansSC-VF.ttf'
    module = importlib.util.spec_from_file_location('font_bake_util', OLD / 'bake_fonts.py')
    util = importlib.util.module_from_spec(module)
    module.loader.exec_module(util)
    directory = W / 'final_font_data'
    directory.mkdir()
    rows = []
    for label, weight, path in [('Regular', 400, src['Regular']), ('Normal350', 350, variable), ('ExtraBold', 800, src['ExtraBold']), ('Heavy900', 900, variable)]:
        prior = Path(previous[label]['path']).read_bytes()
        assert sha(prior) == previous[label]['sha256']
        progress(f'沿用已验收思源黑体{weight}字重，保留原字形设计；本作固定文字{len(required)}字符，需在既有字集补入{len(missing)}字符。')
        data = util.build(path, wanted, label, weight) if missing else prior
        final = TTFont(BytesIO(data))
        before = TTFont(BytesIO(prior))
        for c in SAMPLE + util.EXTRAS:
            assert util.signature(final, c) == util.signature(before, c)
        assert util.fixed_raster(data, 32) == util.fixed_raster(prior, 32)
        dest = directory / (label + '.ttf')
        dest.write_bytes(data)
        assert all((ord(c) in final.getBestCmap() and final['glyf'][final.getBestCmap()[ord(c)]].numberOfContours != 0 for c in required))
        rows.append(dict(label=label, weight=weight, path=str(dest), bytes=len(data), sha256=sha(data), prior_accepted_font_sha256=sha(prior), approved_outlines_metrics_identical=True, fixed_raster_equality={'32': True}, cmap_characters=len(final.getBestCmap()), required_missing=[], required_empty=[]))
    save(W / 'final_required_characters.json', dict(required=''.join(sorted(required)), required_count=len(required), included_repertoire=''.join(map(chr, sorted(wanted))), included_count=len(wanted), added_to_prior_font=''.join(map(chr, sorted(missing)))))
    save(W / 'full_font_bake_audit.json', dict(fonts=rows, required_character_count=len(required), included_character_count=len(wanted), approved_version='v3-inherited-by-user-same-request', required_new_characters=len(missing), runtime_tested=False))
    shutil.copyfile(OLD / 'candidate_font_sources.json', W / 'candidate_font_sources.json')
    member = 'Data/StreamingAssets/prefab/charasel.jp'
    env = UnityPy.load(str(ROOT / member))
    initial = {(o.assets_file.name, o.path_id): sha(o.get_raw_data()) for o in env.objects}
    selected = {}
    for o in env.objects:
        if o.type.name == 'Font':
            t = o.read_typetree()
            label = LABELS[t['m_Name']]
            t['m_FontData'] = (directory / (label + '.ttf')).read_bytes()
            o.save_typetree(t)
            selected[o.assets_file.name, o.path_id] = label
    dest = W / 'font_preview_native' / member
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(env.file.save(packer='lz4'))
    reopened = UnityPy.load(str(dest))
    native = {}
    for o in reopened.objects:
        key = (o.assets_file.name, o.path_id)
        if key in selected:
            data = bytes(o.read_typetree()['m_FontData'])
            assert sha(data) == next((r['sha256'] for r in rows if r['label'] == selected[key]))
            native[selected[key]] = data
        else:
            assert sha(o.get_raw_data()) == initial[key]
    orig = {r['name']: Path(r['extracted']).read_bytes() for r in new['fonts'] if r['bytes']}
    system = (OLD / 'font_sources/system/Switch_STD_NintendoUDSG_R.ttf').read_bytes()
    entries = [('实际 Switch STD 回退', 'Regular', system)] + [(n, l, orig[n]) for n, l in LABELS.items()]
    image = Image.new('RGB', (1500, 1030), '#f3f5f7')
    d = ImageDraw.Draw(image)
    heading = ImageFont.truetype(BytesIO(native['Regular']), 28)
    small = ImageFont.truetype(BytesIO(native['Regular']), 20)
    d.text((32, 20), '《魔界王子 ～魔性の口づけ～》同方案十字核对', font=heading, fill='#202c3c')
    d.text((32, 65), '同一组十字：' + SAMPLE + ' ｜32px；原字体字节与已验收《甘美》对应字形一致', font=small, fill='#42556a')
    for i, (original, label, data) in enumerate(entries):
        y = 115 + 170 * i
        d.rounded_rectangle((24, y, 1476, y + 155), radius=8, fill='white', outline='#d1d8df')
        d.text((42, y + 14), '原版 ' + original, font=small, fill='#202c3c')
        weight = next((r['weight'] for r in rows if r['label'] == label))
        d.text((790, y + 14), f'已验收方案 · 思源黑体 SC {weight}', font=small, fill='#202c3c')
        for x, blob in [(44, data), (790, native[label])]:
            face = ImageFont.truetype(BytesIO(blob), 32)
            d.text((x, y + 90), SAMPLE, font=face, anchor='ls', fill='#323232')
    d.text((32, 986), f'候选取自本作样本资源回读；固定文字{len(required)}字符均覆盖。CPU静态预览，非游戏截图。', font=small, fill='#42556a')
    preview = OUT / '字体同方案十字核对.png'
    image.save(preview)
    approval = dict(version='v3', user_statement='已验收 [NS-JP]魔界王子と魅惑のナイトメア ～魔性の口づけ～ 同样', approval_basis='User explicitly requests the same accepted design; every original face hash and native size/style signature matches. No new family/weight decision inferred.', prior_acceptance=acceptance, source_faces_byte_identical=True, mapping={'system_STD': 400, 'embedded_NewRodin_L': 350, 'embedded_NewRodin_M': 400, 'embedded_NewRodin_B': 800, 'embedded_NewRodin_EB': 900}, preview=str(preview), preview_sha256=sha(preview.read_bytes()), sample=SAMPLE, sample_characters=10, new_character_coverage_only=True, font_data=[dict(label=r['label'], sha256=r['sha256']) for r in rows], runtime_tested=False)
    save(W / 'font_approval_v3.json', approval)
    save(OUT / '字体沿用与覆盖核验.json', approval)
    progress('原始五组字体/回退及原生字号核对一致，按用户“同样”沿用已验收v3方案；已制作本作十字原生资源回读预览，新增字形不改已批准样本轮廓与字宽。')
if __name__ == '__main__':
    main()
