"""Package and independently verify the native Flower & Snow story patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from PIL import ImageFont
from bws_ffu_font import read_uf, utf8key, glyph
from cpk_stream_repack import repack, verify as verify_cpk, file_sha
from build_bws_patch import CPK
from ghp_stcm_rewrite import layout
from stcm_typed_rewrite import verify_soft, u
from mouju_targets import MARK, NAME, HERO_CN, without_styles, plain
from mouju_widths import width
from audit_mouju import E
ROOT = Path(__file__).resolve().parents[1]
TITLE = '01001B900C0E2000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/CONTENTS/'
NAMES = ('GAME_01.cpk', 'GAME_02.cpk', 'SYSTEM.cpk')

def readjson(path):
    return json.loads(path.read_text('utf-8'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def changes(work, name):
    if name == 'SYSTEM.cpk':
        return {'window/font/' + n: work / 'fonts_ready' / n for n in ('advfont1.ffu', 'msgfont.ffu')}
    archive = Path(name).stem
    return {p.relative_to(work / 'scripts_ready' / archive).as_posix(): p for p in (work / 'scripts_ready' / archive).rglob('*') if p.is_file()}

def combine(work, out):
    assert not out.exists(), out
    targets = readjson(work / 'targets/proof.json')
    fonts = readjson(work / 'fonts_ready/proof.json')
    scripts = readjson(work / 'scripts_ready/proof.json')
    assert targets['layout_fitted'] and targets['counts']['inserted_soft_lines'] == 4
    ready = work / 'cpk_ready'
    ready.mkdir(exist_ok=True)
    cpks = {}
    for name in NAMES:
        action = verify_cpk if (ready / name).exists() else repack
        cpks[name] = action(work / 'resources/CONTENTS' / name, ready / name, changes(work, name))
        print('Mode 3 CPK readback PASS', name, cpks[name], flush=True)
    report = {'title_id': TITLE, 'patch_version': '0.1.0', 'game_version': 0, 'runtime_tested': False, 'source': readjson(work / 'source_verification.json'), 'alignment': readjson(work / 'translation_audit.json'), 'targets': targets, 'fonts': fonts, 'scripts': scripts, 'cpk': cpks, 'limitations': ['仅完成静态检查，未启动游戏；实际字体选择、字号缩放、姓名输入及所有路线运行需实机确认。', '剧情、选项和姓名变体使用提供的校对人工译文，34 处不同措辞变体有独立来源适配；19 处姓名模板保持原生两个姓名槽。', '名札、默认姓名、系统菜单、系统通知、图片及操作教程未全面汉化。', '长行优先使用已有空参数，四处原生同框续行未增加等待、语音或分支。']}
    with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        for name in NAMES:
            print('Writing ZIP', name, flush=True)
            z.write(ready / name, PREFIX + name)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        z.writestr('文本与姓名适配来源.json', json.dumps(targets['events'], ensure_ascii=False, indent=2) + '\n')
        z.writestr('安装说明.txt', f"猛獣使いと王子様 ～Flower ＆ Snow～ for Nintendo Switch 简体中文剧情测试补丁 v0.1.0\n适用标题 ID {TITLE}{_ptp_config.value('text_data_c502890eda')}")
        z.write(ROOT / 'resources/fonts/OFL.txt', '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((cpks[n]['output_sha256'] + '  ' + PREFIX + n + '\n' for n in NAMES)))
    print('ZIP ready; independent verification starts', flush=True)

def verify(work, out):
    targetsproof = readjson(work / 'targets/proof.json')
    fontproof = readjson(work / 'fonts_ready/proof.json')
    scriptproof = readjson(work / 'scripts_ready/proof.json')
    groups = readjson(work / 'targets/groups.json')
    expected = {}
    additions = defaultdict(list)
    actual = {}
    totals = Counter()
    fonts = {}
    bounds = {'advfont1.ffu': 1514, 'msgfont.ffu': 2042}
    for archive in ('GAME_01', 'GAME_02'):
        for p in (work / 'targets' / archive).rglob('*.json'):
            relative = p.relative_to(work / 'targets' / archive).as_posix().removesuffix('.json')
            expected[archive, relative] = {int(f): s for f, s in readjson(p).items()}
    for r in targetsproof['additions']:
        additions[r['archive'], r['file']].append(r)
    readback = work / 'zip_readback'
    readback.mkdir(exist_ok=True)
    with zipfile.ZipFile(out) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        manifest = {n: d for d, n in (s.split('  ', 1) for s in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert set(manifest) == {PREFIX + n for n in NAMES} == {n for n in z.namelist() if n.startswith('atmosphere/')}
        report = json.loads(z.read('校验报告.json'))
        assert report['title_id'] == TITLE and report['runtime_tested'] is False
        assert report['targets'] == targetsproof and report['scripts'] == scriptproof and (report['fonts'] == fontproof)
        for name in NAMES:
            dest = readback / name
            with z.open(PREFIX + name) as src, dest.open('wb') as f:
                shutil.copyfileobj(src, f, 8 * 1024 * 1024)
            assert file_sha(dest) == manifest[PREFIX + name]
            assert verify_cpk(work / 'resources/CONTENTS' / name, dest, changes(work, name)) == report['cpk'][name]
            print('Final ZIP CPK, GTOC and unchanged packed members PASS', name, flush=True)
        for name in z.namelist():
            if name not in manifest:
                z.read(name)
    for name in NAMES:
        old = CPK(str(work / 'resources/CONTENTS' / name))
        new = CPK(str(readback / name))
        lookup = {e['name']: e for e in new.entries}
        archive = Path(name).stem
        try:
            for e in old.entries:
                if name == 'SYSTEM.cpk' and e['name'] in ('window/font/advfont1.ffu', 'window/font/msgfont.ffu'):
                    data = new.raw(lookup[e['name']])
                    fontname = e['file']
                    proof = fontproof['fonts'][fontname]
                    assert sha(data) == proof['sha256'] and sha(old.raw(e)) == proof['source_sha256']
                    font = read_uf(data)
                    fonts[fontname] = font
                    face = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), proof['font_size'])
                    for c in targetsproof['required_characters']:
                        assert utf8key(c) in font.mapping
                        if not c.isspace():
                            assert font.glyphs[font.mapping[utf8key(c)]] == glyph(face, c, proof['height'], proof['baseline'], palette=font.prefix)
                        totals['verified_required_glyphs'] += 1
                    for item in proof['extension']:
                        assert font.mapping[int(item['code'], 16)] == item['index']
                        totals['verified_added_glyphs'] += 1
                if name == 'SYSTEM.cpk' or e['dir'].lower() != 'script':
                    continue
                raw = old.raw(e)
                if not raw.startswith(b'STCM2L'):
                    continue
                key = (archive, e['name'])
                data = new.raw(lookup[e['name']])
                if key in expected:
                    assert sha(raw) == scriptproof['files'][archive + '/' + e['name']]['source_sha256']
                    assert sha(data) == scriptproof['files'][archive + '/' + e['name']]['sha256']
                    values, proof = verify_soft(raw, data, expected[key], additions[key])
                    actual[key] = values
                    totals['changed_scripts'] += 1
                    totals['text_fields'] += len(values)
                    totals['inserted_soft_lines'] += len(additions[key])
                    totals['typed_references_in_changed_scripts'] += proof['references']
                else:
                    assert data == raw
                recs = E.walk(work / 'scripts' / archive / e['name'])
                assert recs and recs[-1][0] + recs[-1][3] == u(raw, 32) - 8
                totals['original_commands'] += len(recs)
                totals['native_scripts'] += 1
        finally:
            old.f.close()
            new.f.close()
    field_versions = {}
    for row in groups:
        key = (row['archive'], row['file'])
        values = actual[key]
        for version in row['versions']:
            parts = [values[f] for f in version['fields']]
            text = ''.join(parts)
            assert without_styles(text) == version['expected']
            totals['dynamic_name_1'] += text.count('#Name[1]')
            totals['dynamic_name_2'] += text.count('#Name[2]')
            totals['primary_groups' if version['version'] == 'primary' else 'alternate_groups'] += 1
            for field in version['fields']:
                field_versions[key + (field,)] = parts
            for part in parts:
                for name, font in fonts.items():
                    assert width(part, font) <= bounds[name], (key, name, part, width(part, font))
    for event in targetsproof['events']:
        if event['kind'] != 'Bind original inline style to translated term':
            continue
        parts = field_versions[event['archive'], event['file'], event['offset']]
        assert any((event['open'] + event['target_word'] + event['close'] in part for part in parts)), event
        totals['verified_style_terms'] += 1
    adaptations = {(e['archive'], e['file'], e['offset']): e['target'] for e in targetsproof['events'] if e['kind'].startswith(('Restore original Name[1]', 'Restore independent original Name[2]'))}
    group_iter = iter(groups)
    for line in (work / 'aligned_rows.jsonl').open(encoding='utf-8'):
        source = json.loads(line)
        group = next(group_iter)
        assert (group['archive'], group['file']) == (source['archive'], source['file'])
        loc = (source['archive'], source['file'], source['records'][0][0])
        provided = adaptations.get(loc, source['translation'])
        actual_text = without_styles(''.join((actual[loc[:2]][f] for f in group['versions'][0]['fields'])))
        expand = lambda t: t.replace('#Name[1]', HERO_CN).replace('#Name[2]', HERO_CN)
        assert expand(actual_text) == expand(provided), (loc, actual_text, provided)
    assert next(group_iter, None) is None
    assert totals['native_scripts'] == 384 and totals['original_commands'] == 638987
    assert totals['changed_scripts'] == 179 and totals['text_fields'] == 76624 and (totals['inserted_soft_lines'] == 4)
    assert totals['primary_groups'] == 39985 and totals['alternate_groups'] == 502
    assert totals['dynamic_name_1'] == 1604 and totals['dynamic_name_2'] == 28 and (totals['verified_style_terms'] == 93)
    assert totals['verified_required_glyphs'] == 6020 and totals['verified_added_glyphs'] == 2238
    result = dict(totals, archive_sha256=file_sha(out), archive_bytes=out.stat().st_size, runtime_tested=False)
    (work / 'zip_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Flower & Snow FINAL ZIP static verification PASS', result, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('--verify-only', action='store_true')
    a = p.parse_args()
    if not a.verify_only:
        combine(a.work, a.archive)
    verify(a.work, a.archive)
