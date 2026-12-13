"""Read accepted files, verify the requested font, and freeze text and breaks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from io import BytesIO
from collections import Counter
import json, re, zipfile
from pathlib import Path
from functools import lru_cache
from common import *
import UnityPy, freetype
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from PIL import Image, ImageDraw, ImageFont
SAMPLE = '永夜魔界王子心之物語'
MACROS = {'/last_name/': '霜' * 9, '/first_name/': '霜' * 9, '/pet_name/': '霜' * 10}

def measure_factory(data, name_lengths=(9, 9, 10)):
    f = TTFont(BytesIO(data))
    cmap = f.getBestCmap()
    em = f['head'].unitsPerEm
    face = freetype.Face(BytesIO(data))
    adv = {}
    expansions = {k: '霜' * n for k, n in zip(['/last_name/', '/first_name/', '/pet_name/'], name_lengths)}

    @lru_cache(None)
    def measure(text, size=32, stress=True):
        text = text.replace(';', ',').replace('/,/', ';')
        for k, v in (expansions if stress else {'/last_name/': '关口', '/first_name/': '真由', '/pet_name/': '罗宾'}).items():
            text = text.replace(k, v)
        assert not re.search('/[a-z_]+/', text), text
        text = ''.join((c for c in text if c not in '\t\r\n\u200b'))
        total = 0
        for c in text:
            key = (c, size)
            if key not in adv:
                face.set_pixel_sizes(0, size)
                face.load_char(c, freetype.FT_LOAD_DEFAULT)
                adv[key] = face.glyph.advance.x / 64
            total += adv[key]
        return max(total, sum((f['hmtx'][cmap[ord(c)]][0] * size / em for c in text)))
    return measure

def main():
    assert file_sha(SERIF) == SERIF_SHA
    fontdata = SERIF.read_bytes()
    font = TTFont(BytesIO(fontdata))
    cmap = font.getBestCmap()
    gs = font.getGlyphSet()
    measure = measure_factory(fontdata)
    for key in KEYS:
        c = config(key)
        dest = c['work']
        dest.mkdir(parents=True, exist_ok=True)
        progress(f"《{c['label']}》核验已验收r3 ZIP、当前Eden文件及字体覆盖；冻结全部剧情/界面字节与软换行。")
        assert file_sha(c['baseline']) == c['baseline_sha256']
        installed = verify_tree(c['old_installation']['installed_path'], c['old_installation']['payloads'])
        old = c['old_work']
        pkg = read(old / 'candidate_package.json')
        layout = Path(pkg['layout_path'])
        rows = [json.loads(l) for l in layout.read_text('utf8').splitlines()]
        corpuspath = old / ('full_visible_corpus_coverage.json' if (old / 'full_visible_corpus_coverage.json').exists() else 'final_required_characters.json')
        corpus = read(corpuspath)['required']
        missing = [ch for ch in corpus if ord(ch) not in cmap]
        assert not missing, missing
        face = freetype.Face(BytesIO(fontdata))
        face.set_pixel_sizes(0, 32)
        for ch in corpus:
            pen = BoundsPen(gs)
            gs[cmap[ord(ch)]].draw(pen)
            assert pen.bounds is not None, ch
            assert face.get_char_index(ord(ch))
            face.load_char(ch, freetype.FT_LOAD_RENDER)
            assert any(face.glyph.bitmap.buffer), ch
        prior_fonts = read(old / 'embedded_font_manifest.json')
        fontspec = []
        overflow = []
        choice_overflow = []
        maxwidth = 0
        maxchoice = 0
        rowcounts = Counter()
        payloads = []
        script_count = 0
        with zipfile.ZipFile(c['baseline']) as z:
            assert z.testzip() is None
            names = z.namelist()
            assert len(names) == len(set(names))
            manifest = json.loads(z.read('manifest.json'))
            assert manifest['title_id'] == c['title_id']
            assert manifest['game_version'] == '1.0.0'
            for entry in manifest['files']:
                raw = z.read(entry['path'])
                assert len(raw) == entry['bytes'] and sha(raw) == entry['sha256']
                if entry['path'].startswith('atmosphere/'):
                    payloads.append(entry)
                    script_count += entry['path'].startswith(c['prefix'] + 'Data/StreamingAssets/snr/')
            for b in prior_fonts['bundles']:
                raw = z.read(b['member'])
                assert sha(raw) == b['candidate_sha256']
                fonts = []
                for f in b['fonts']:
                    target = SERIF_SHA if f['name'] == 'FOT-TsukuMinPro-D' else f['font_sha256']
                    fonts.append(dict(f, font_sha256=target))
                fontspec.append(dict(member=b['member'], baseline_sha256=sha(raw), fonts=fonts))
            sample_bundle = c['prefix'] + 'Data/StreamingAssets/prefab/advui.jp'
            env = UnityPy.load(z.read(sample_bundle))
            current = next((bytes(o.read_typetree()['m_FontData']) for o in env.objects if o.type.name == 'Font' and o.read_typetree()['m_Name'] == 'FOT-TsukuMinPro-D'))
            old_measure = measure_factory(current)
            tables = {}
            for r in rows:
                member = c['prefix'] + r['member']
                if member not in tables:
                    tables[member] = [line.split(',') for line in z.read(member).decode('utf-8-sig').splitlines()]
                assert tables[member][r['row'] - 1][r['field']] == r['target'], r
                if r['kind'] == 'body_or_title_or_prompt':
                    lines = r['target'].split('/n/')
                    rowcounts[len(lines)] += 1
                    for line in lines:
                        value = max(measure(line), old_measure(line))
                        maxwidth = max(maxwidth, value)
                        if value > 800.00001:
                            overflow.append(dict(member=r['member'], row=r['row'], line=line, width=value))
                elif r['kind'] == 'choice':
                    values = [measure(t, 30) for t in r['target'].split('/n/')]
                    maxchoice = max(maxchoice, max(values))
                    if max(values) > 660:
                        choice_overflow.append(dict(member=r['member'], row=r['row'], text=r['target'], widths=values))
        height = (font['hhea'].ascent - font['hhea'].descent + font['hhea'].lineGap) * 32 / font['head'].unitsPerEm
        conservative = height * (1 + (max(rowcounts) - 1) * 0.7)
        assert conservative <= 150
        save(dest / 'embedded_font_manifest.json', dict(schema_version=1, bundles=fontspec))
        save(dest / 'frozen_baseline_payloads.json', payloads)
        report = dict(status='PASS' if not overflow and (not choice_overflow) else 'OVERFLOW_REVIEW_REQUIRED', title_id=c['title_id'], baseline=str(c['baseline']), baseline_sha256=c['baseline_sha256'], old_installation_verified_files=installed, font_sha256=SERIF_SHA, required=corpus, required_count=len(corpus), missing=[], empty=[], blank_rasters=[], cmap_characters=len(cmap), font_change='All ten FOT-TsukuMinPro-D instances only; exact current NewRodin/fallback font bytes preserved.', scripts=script_count, visible_fields=len(rows), layout_path=str(layout), layout_sha256=file_sha(layout), explicit_line_counts=dict(rowcounts), max_shared_width=maxwidth, max_choice_width=maxchoice, serif_conservative_height=conservative, shared_limit=800, choice_limit=660, stress_names={'surname': 9, 'given_name': 9, 'pet': 10}, overflow=overflow, choice_overflow=choice_overflow, runtime_tested=False, font_confirmation='User explicitly requests the same Source Han Serif SC face after approving A for Temptation; no new family or weight introduced.')
        save(dest / 'preflight.json', report)
        label_font = ImageFont.truetype(BytesIO(current), 22)
        canvas = Image.new('RGB', (1400, 470), '#f3f5f7')
        d = ImageDraw.Draw(canvas)
        d.text((28, 18), f"《{c['label']}》正文十字字体核对：沿用已确认A方案", font=label_font, fill='#243449')
        for i, (caption, data) in enumerate([('已验收黑体400', current), ('本次思源宋体600', fontdata)]):
            y = 70 + i * 175
            d.rectangle((20, y, 1380, y + 160), fill='white', outline='#c3ced9')
            d.text((36, y + 10), caption, font=label_font, fill='#243449')
            f = ImageFont.truetype(BytesIO(data), 32)
            d.text((40, y + 77), SAMPLE, font=f, anchor='ls', fill='#303030')
            d.text((40, y + 126), '「请与我一起走向明天，永远……」0123456789', font=f, anchor='ls', fill='#303030')
        d.text((28, 433), f'32px静态字体预览，非游戏截图；覆盖{len(corpus)}字符。字体/字号外的资源保持原样。', font=label_font, fill='#526478')
        canvas.save(c['output'] / '字体核对_宋体A_v1.1.1.png')
        progress(f"《{c['label']}》覆盖{len(corpus)}字符、旧Eden {installed}文件一致；宋体排版超宽{len(overflow)}、选项超宽{len(choice_overflow)}；原软换行已冻结。")
        print(json.dumps({k: v for k, v in report.items() if k not in ['required', 'font_confirmation']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
