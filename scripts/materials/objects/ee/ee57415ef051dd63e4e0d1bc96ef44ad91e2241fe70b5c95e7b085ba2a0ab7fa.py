"""Package and independently verify both native Beasts story archives and fonts."""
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
from build_bws_patch import CPK
from bws_ffu_font import read_uf, utf8key, glyph
from cpk_stream_repack import repack, verify as verify_cpk, file_sha
from ghp_stcm_rewrite import layout
from stcm_typed_rewrite import verify_soft, u
from mouju_targets import MARK, without_styles
from beasts_variants import FULL, NICK, NAME, ALIAS
from beasts_widths import width
ROOT = Path(__file__).resolve().parents[1]
TITLE = '010035001D1B2000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
NAMES = ('STORY_01.CPK', 'STORY_02.CPK', 'SYSTEM.CPK')

def readjson(path):
    return json.loads(path.read_text('utf-8'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def changes(work, name):
    if name == 'SYSTEM.CPK':
        return {'WINDOW/FONT/' + n: work / 'fonts_ready' / n for n in ('advfont.ffu', 'advfont2.ffu')}
    archive = Path(name).stem
    return {p.relative_to(work / 'scripts_ready' / archive).as_posix(): p for p in (work / 'scripts_ready' / archive).rglob('*') if p.is_file()}

def combine(work, out):
    assert not out.exists(), out
    target = readjson(work / 'targets/proof.json')
    scripts = readjson(work / 'scripts_ready/proof.json')
    fonts = readjson(work / 'fonts_ready/proof.json')
    assert target['layout_fitted'] and target['counts']['inserted_soft_lines'] == 1
    ready = work / 'cpk_ready'
    ready.mkdir(exist_ok=True)
    cpks = {}
    for name in NAMES:
        action = verify_cpk if (ready / name).exists() else repack
        cpks[name] = action(work / 'resources' / name, ready / name, changes(work, name))
        print('Beasts CPK readback PASS', name, cpks[name], flush=True)
    report = {'title_id': TITLE, 'patch_version': '0.1.0', 'game_version': 0, 'runtime_tested': False, 'source': readjson(work / 'source_verification.json'), 'alignment': readjson(work / 'translation_audit.json'), 'targets': target, 'scripts': scripts, 'fonts': fonts, 'cpk': cpks, 'notes': ['正文、章节标题和选项以提供的人工译文为主；原生页界与双姓名/称谓分支保留。', '134 组合并人工译文分回 273 个原生框；3 框拼接人工片段，14 处错误样式文本修复，6 框使用人工译文精确子段；另补 5 个保留编号的路由标签。', '原包 DATABASE 字典表含其它作品残留内容（包括榎本峰雄的条目），本补丁保持这些表和原索引，不误作本作正文回填。', '仅静态验证，未启动游戏；名札、默认姓名、菜单、图片和教程未全面汉化，实机排版和自定义姓名仍需确认。']}
    with zipfile.ZipFile(out, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as z:
        for name in NAMES:
            z.write(ready / name, PREFIX + name)
        z.writestr('校验报告.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
        for source, dest in [('translation_spans.json', '跨页人工译文分配.json'), ('translation_joins.json', '人工片段合并来源.json'), ('primary_adaptations.json', '主记录适配来源.json'), ('variant_adaptations.json', '姓名与称谓分支来源.json')]:
            z.write(work / source, dest)
        z.write(ROOT / 'resources/fonts/OFL.txt', '霞鹜文楷_OFL.txt')
        z.writestr('SHA256SUMS.txt', ''.join((cpks[n]['output_sha256'] + '  ' + PREFIX + n + '\n' for n in NAMES)))
        z.writestr('安装说明.txt', f"猛獣たちとお姫様 for Nintendo Switch 简体中文剧情测试补丁 v0.1.0\n适用标题 ID {TITLE}{_ptp_config.value('text_data_c383badc2c')}")
    print('Beasts ZIP created; independent readback starts', flush=True)

def verify(work, out):
    target = readjson(work / 'targets/proof.json')
    scripts = readjson(work / 'scripts_ready/proof.json')
    fonts_proof = readjson(work / 'fonts_ready/proof.json')
    expected = {}
    extra = defaultdict(list)
    actual = {}
    stats = Counter()
    fonts = {}
    groups = readjson(work / 'targets/groups.json')
    for archive in ('STORY_01', 'STORY_02'):
        for p in (work / 'targets' / archive).rglob('*.json'):
            relative = p.relative_to(work / 'targets' / archive).as_posix().removesuffix('.json')
            expected[archive, relative] = {int(f): t for f, t in readjson(p).items()}
    for row in target['additions']:
        extra[row['archive'], row['file']].append(row)
    readback = work / 'zip_readback'
    readback.mkdir(exist_ok=True)
    with zipfile.ZipFile(out) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        sums = {name: digest for digest, name in (s.split('  ', 1) for s in z.read('SHA256SUMS.txt').decode('ascii').splitlines())}
        assert set(sums) == {PREFIX + n for n in NAMES} == {n for n in z.namelist() if n.startswith('atmosphere/')}
        report = json.loads(z.read('校验报告.json'))
        assert report['title_id'] == TITLE and report['runtime_tested'] is False
        assert report['alignment'] == readjson(work / 'translation_audit.json')
        assert report['targets'] == target and report['scripts'] == scripts and (report['fonts'] == fonts_proof)
        for name in NAMES:
            dest = readback / name
            with z.open(PREFIX + name) as source, dest.open('wb') as f:
                shutil.copyfileobj(source, f, 8 * 1024 * 1024)
            assert file_sha(dest) == sums[PREFIX + name]
            assert verify_cpk(work / 'resources' / name, dest, changes(work, name)) == report['cpk'][name]
            print('Final ZIP CPK/GTOC and unchanged-member bytes PASS', name, flush=True)
        for name in z.namelist():
            if name not in sums:
                z.read(name)
    for name in NAMES:
        old = CPK(str(work / 'resources' / name))
        new = CPK(str(readback / name))
        lookup = {e['name']: e for e in new.entries}
        archive = Path(name).stem
        try:
            for entry in old.entries:
                filename = entry['name']
                if name == 'SYSTEM.CPK':
                    if filename not in ('WINDOW/FONT/advfont.ffu', 'WINDOW/FONT/advfont2.ffu'):
                        continue
                    proof = fonts_proof['fonts'][entry['file']]
                    data = new.raw(lookup[filename])
                    assert sha(data) == proof['sha256'] and sha(old.raw(entry)) == proof['source_sha256']
                    font = read_uf(data)
                    fonts[entry['file']] = font
                    face = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), proof['font_size'])
                    for c in target['required_characters']:
                        assert utf8key(c) in font.mapping
                        if not c.isspace():
                            assert font.glyphs[font.mapping[utf8key(c)]] == glyph(face, c, proof['height'], proof['baseline'], palette=font.prefix)
                        stats['required_glyph_checks'] += 1
                    for item in proof['extension']:
                        assert font.mapping[int(item['code'], 16)] == item['index']
                        stats['added_glyph_checks'] += 1
                    continue
                source = old.raw(entry)
                data = new.raw(lookup[filename])
                assert source.startswith(b'STCM2L')
                cmds, refs = layout(source, 2)
                stats['original_commands'] += len(cmds)
                stats['original_references'] += len(refs)
                stats['native_scripts'] += 1
                key = (archive, filename)
                if key in expected:
                    assert sha(source) == scripts['files'][archive + '/' + filename]['source_sha256'] and sha(data) == scripts['files'][archive + '/' + filename]['sha256']
                    texts, proof = verify_soft(source, data, expected[key], extra[key])
                    actual[key] = texts
                    stats['changed_scripts'] += 1
                    stats['text_fields'] += len(texts)
                    stats['inserted_soft_lines'] += len(extra[key])
                else:
                    assert source == data
                finalcmds, finalrefs = layout(data, 2)
                stats['final_commands'] += len(finalcmds)
                stats['final_references'] += len(finalrefs)
        finally:
            old.f.close()
            new.f.close()
    row_iter = iter(groups)
    adaptations = {(e['archive'], e['file'], e['offset']): e for e in readjson(work / 'variant_adaptations.json') if 'target' in e and 'alternate_source' in e}
    for line in (work / 'aligned_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        group = next(row_iter)
        key = (row['archive'], row['file'])
        assert key == (group['archive'], group['file'])
        expected_texts = [row['native_translation']] + row['native_alternates']
        source_versions = [row['records']] + row['alternates']
        for vindex, (version, wanted, source_records) in enumerate(zip(group['versions'], expected_texts, source_versions)):
            parts = [actual[key][f] for f in version['fields']]
            text = ''.join(parts)
            assert without_styles(text) == wanted == version['expected']
            source_text = ''.join((r[1] for r in source_records))
            assert NAME.findall(text) == NAME.findall(source_text)
            assert Counter((m for m in MARK.findall(text) if not NAME.fullmatch(m))) == Counter((m for m in MARK.findall(source_text) if not NAME.fullmatch(m)))
            if vindex == 0:
                provided = row['translation']
            else:
                provided = row['alternate_translations'][vindex - 1]
                if provided is None:
                    provided = adaptations[key + (source_records[0][0],)]['target']
            if not NAME.search(source_text):
                assert without_styles(text) == provided
            else:
                masked = lambda t: ALIAS.sub('@', NAME.sub('@', t))
                assert masked(without_styles(text)) == masked(provided)
            assert '#Scale"' not in text and '#Scale“' not in text
            stats['name_1'] += text.count('#Name[1]')
            stats['name_2'] += text.count('#Name[2]')
            stats['scale_tokens'] += text.count('#Scale[1.05]')
            stats['primary_groups' if version['version'] == 'primary' else 'alternate_groups'] += 1
            for part in parts:
                for fontname, font in fonts.items():
                    assert width(part, font) <= target['bounds'][fontname], (key, part)
        stats[{'B': 'body', 'O': 'choices', 'T': 'titles'}[row['kind']]] += 1
    assert next(row_iter, None) is None
    assert stats['native_scripts'] == 289 and stats['original_commands'] == 1356803 and (stats['final_commands'] == 1356804)
    assert stats['original_references'] == 2834142 and stats['final_references'] == 2834144
    assert stats['changed_scripts'] == 266 and stats['text_fields'] == 80103 and (stats['inserted_soft_lines'] == 1)
    assert stats['primary_groups'] == 46621 and stats['alternate_groups'] == 798
    assert stats['body'] == 46340 and stats['choices'] == 212 and (stats['titles'] == 69)
    assert stats['name_1'] == 326 and stats['name_2'] == 323 and (stats['scale_tokens'] == 14)
    assert stats['required_glyph_checks'] == 6134 and stats['added_glyph_checks'] == 2186
    original_rows = {(r['archive'], r['file'], r['records'][0][0]): r for r in (json.loads(s) for s in (work / 'aligned_rows.jsonl').open(encoding='utf-8'))}
    for span in readjson(work / 'translation_spans.json'):
        assert ''.join((original_rows[span['archive'], span['file'], f]['translation'] for f in span['offsets'])) == span['provided']
    result = dict(stats, archive_sha256=file_sha(out), archive_bytes=out.stat().st_size, runtime_tested=False)
    (work / 'zip_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Beasts FINAL ZIP independent static verification PASS', result, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('--verify-only', action='store_true')
    a = p.parse_args()
    if not a.verify_only:
        combine(a.work, a.archive)
    verify(a.work, a.archive)
