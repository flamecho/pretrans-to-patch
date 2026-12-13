"""Independent sealed ZIP checks; every non-font runtime byte stays accepted."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from io import BytesIO
from collections import Counter
from pathlib import PurePosixPath
import json, zipfile
from common import *
from preflight import measure_factory, SAMPLE
from verify_patch_zip import verify as verify_zip
from verify_unity_embedded_fonts import verify_archives
import UnityPy, freetype
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from PIL import Image, ImageDraw, ImageFont

def main():
    for key in KEYS:
        c = config(key)
        p = read(c['work'] / 'candidate_package.json')
        archive = Path(p['path'])
        assert file_sha(archive) == p['sha256'] and file_sha(c['baseline']) == c['baseline_sha256']
        pre = read(c['work'] / 'preflight.json')
        assert pre['status'] == 'PASS'
        generic = verify_zip(archive, 'manifest.json', [])
        save(c['work'] / 'generic_zip_verification.json', generic)
        spec = read(c['work'] / 'embedded_font_manifest.json')
        progress(f"《{c['label']}》独立回读ZIP：核对54处字体与全部未改对象，并逐字节比较原译文、换行及原生补丁。")
        fontproof = verify_archives(c['baseline'], archive, spec)
        assert fontproof['font_objects_checked'] == 54 and fontproof['bundles_checked'] == 11
        save(c['work'] / 'sealed_embedded_font_verification.json', fontproof)
        with zipfile.ZipFile(c['baseline']) as old, zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
            expected = {n for n in old.namelist() if n.startswith('atmosphere/')}
            actual = {n for n in z.namelist() if n.startswith('atmosphere/')}
            assert actual == expected
            changed = {b['member'] for b in p['changed_bundles']}
            assert len(changed) == 10
            scripts = []
            identical = []
            for name in sorted(actual):
                if name in changed:
                    continue
                assert z.read(name) == old.read(name), name
                identical.append(name)
                if name.startswith(c['prefix'] + 'Data/StreamingAssets/snr/'):
                    scripts.append(name)
            assert len(scripts) == pre['scripts']
            ips = [n for n in actual if n.endswith('.ips')]
            assert len(ips) == 1 and ips[0].endswith(c['build_id'] + '.ips')
            assert z.read(ips[0]) == old.read(ips[0])
            assert '说明与许可/思源宋体_LICENSE.txt' in z.namelist()
            assert z.read('说明与许可/思源宋体_LICENSE.txt') == SOURCE_LICENSE.read_bytes()
            env = UnityPy.load(z.read(c['prefix'] + 'Data/StreamingAssets/prefab/advui.jp'))
            native = next((bytes(o.read_typetree()['m_FontData']) for o in env.objects if o.type.name == 'Font' and o.read_typetree()['m_Name'] == 'FOT-TsukuMinPro-D'))
            assert sha(native) == SERIF_SHA
            current_font = TTFont(BytesIO(native))
            cmap = current_font.getBestCmap()
            gs = current_font.getGlyphSet()
            face = freetype.Face(BytesIO(native))
            face.set_pixel_sizes(0, 32)
            for ch in pre['required']:
                assert ord(ch) in cmap and face.get_char_index(ord(ch))
                pen = BoundsPen(gs)
                gs[cmap[ord(ch)]].draw(pen)
                assert pen.bounds is not None
                face.load_char(ch, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_AUTOHINT)
                assert any(face.glyph.bitmap.buffer)
            rows = [json.loads(l) for l in Path(pre['layout_path']).read_text('utf8').splitlines()]
            n = pre['accepted_stress_basis']['surname']
            measure = measure_factory(native, (n, n, 10))
            maxw = 0
            maxchoice = 0
            tables = {}
            rowcount = Counter()
            for r in rows:
                member = c['prefix'] + r['member']
                if member not in tables:
                    tables[member] = [line.split(',') for line in z.read(member).decode('utf-8-sig').splitlines()]
                assert tables[member][r['row'] - 1][r['field']] == r['target']
                if r['kind'] == 'body_or_title_or_prompt':
                    lines = r['target'].split('/n/')
                    rowcount[len(lines)] += 1
                    for line in lines:
                        maxw = max(maxw, measure(line))
                elif r['kind'] == 'choice':
                    for line in r['target'].split('/n/'):
                        maxchoice = max(maxchoice, measure(line, 30))
            assert maxw <= 800.00001 and maxchoice <= 660
            selected = []
            for r in rows:
                if r['kind'] == 'body_or_title_or_prompt' and r['target'].count('/n/') == 2 and (len(r['target']) > 50):
                    selected.append(r)
                    if len(selected) == 2:
                        break
            img = Image.new('RGB', (1200, 680), '#f3f5f7')
            d = ImageDraw.Draw(img)
            label = ImageFont.truetype(BytesIO(native), 22)
            body = ImageFont.truetype(BytesIO(native), 32)
            d.text((24, 18), f"《{c['label']}》成品ZIP实际宋体 · 静态抽查（非游戏截图）", font=label, fill='#263447')
            d.rectangle((20, 64, 1180, 178), fill='white', outline='#c2ccd7')
            d.text((38, 112), SAMPLE, font=body, anchor='ls', fill='#303030')
            d.text((38, 158), '「请与我一起走向明天，永远……」0123456789', font=body, anchor='ls', fill='#303030')
            pitch = (current_font['hhea'].ascent - current_font['hhea'].descent + current_font['hhea'].lineGap) * 32 / current_font['head'].unitsPerEm * 0.7
            for i, r in enumerate(selected):
                y = 200 + i * 225
                d.rectangle((20, y, 1180, y + 204), fill='white', outline='#c2ccd7')
                d.text((36, y + 12), r['member'].rsplit('/', 1)[-1] + ':' + str(r['row']) + ' / 原版字号32px与原行距参数', font=label, fill='#536577')
                text = r['target']
                for k, v in {'/last_name/': '关口', '/first_name/': '真由', '/pet_name/': '罗宾'}.items():
                    text = text.replace(k, v)
                baseline = y + 80
                for line in text.split('/n/'):
                    d.text((40, baseline), line, font=body, anchor='ls', fill='#303030')
                    baseline += pitch
            img.save(c['output'] / '成品宋体静态抽查_v1.1.1.png')
        result = dict(status='PASS', package=p, title_id=c['title_id'], build_id=c['build_id'], font_instances_checked=54, changed_font_instances=10, font_bundles_checked=11, changed_font_bundles=10, required_characters=pre['required_count'], glyphs_missing=[], glyphs_empty=[], native32_blank=[], runtime_files=len(actual), all_scripts_byte_identical=len(scripts), all_text_and_soft_breaks_byte_identical=True, nonfont_objects_unchanged=True, metadata_ips_images_byte_identical=True, all_other_runtime_files_identical=len(identical), max_width_at_accepted_name_stress=maxw, max_choice_width=maxchoice, accepted_name_stress=n, extra_9char_preexisting_overflow=pre['extra_9char_baseline_overflow_count'], introduced_font_overflows=0, source_original_not_written=True, runtime_tested=False)
        save(c['work'] / 'release_verification.json', result)
        progress(f"《{c['label']}》封包核验通过：54字体实例（10处换宋体）、{len(scripts)}份脚本字节完全一致、所需{pre['required_count']}字符非空；没有新增超宽，未运行游戏。")
        print(json.dumps({k: v for k, v in result.items() if k != 'package'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
