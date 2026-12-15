"""Rebuild the shipped font cells with shared baseline and native half-width sampling."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile
from PIL import Image, ImageFont
from prepare_shini import archive
from shini_font import atlas, box, PIXELS
from shini_font_layout import baseline_glyph, typography
from shini_script_candidate import pack_archive
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_f704b9b3d3')
OUT = WORK / 'repair_v0.3.1'
PREFIX = 'atmosphere/contents/0100AFA01750C000/romfs/'
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
OLD_SHA = 'c14fb4a98ac3a0361fd72df4bbb3de14461b22900bcaec1853ed4441a74a127e'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build():
    OUT.mkdir(exist_ok=True)
    source = WORK / '死神と少女_简体中文修复候选_v0.3.0_适用1.0.2.zip'
    assert sha(source.read_bytes()) == OLD_SHA
    with zipfile.ZipFile(source) as package:
        payload = {n: package.read(n) for n in package.namelist() if n.startswith('atmosphere/')}
        extras = {n: package.read(n) for n in package.namelist() if not n.startswith('atmosphere/')}
    unpacked = OUT / 'unpacked'
    unpacked.mkdir(exist_ok=True)
    for name in ('FONTDATA.BIN', 'FONTDATA.ARC'):
        (unpacked / name).write_bytes(payload[PREFIX + name])
    entries, data = archive.load(unpacked / 'FONTDATA.BIN', unpacked / 'FONTDATA.ARC')
    fonts = {entry['name']: archive.unpack_entry(data, entry) for entry in entries}
    prior = dict(fonts)
    summary = json.loads((WORK / 'repair_v0.3.0/font_summary.json').read_text('utf-8'))
    image = atlas(fonts['FONTMARU'])
    face = ImageFont.truetype(str(FONT), 55)
    metrics = {}
    counts = Counter()
    for encoded_index, char in summary['all_wenkai_cells'].items():
        index = int(encoded_index)
        tile, details = baseline_glyph(face, char, sample_width=30 if index < 256 else 60, details=True)
        image.paste(tile, box(index))
        metrics[encoded_index] = details
        counts['main_glyphs'] += 1
        counts['half_width_glyphs'] += index < 256
        counts['edge_rows_folded'] += details['edge_rows_folded']
    fonts['FONTMARU'] = fonts['FONTMARU'][:PIXELS] + image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    ruby = fonts['RUBYFILE']
    palette = [ruby[18 + 4 * i + 3] for i in range(256)]
    lookup = [min(range(256), key=lambda i: (abs(palette[i] - v), i)) for v in range(256)]
    ruby_image = Image.frombytes('L', (480, 480), ruby[1042:]).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    ruby_face = ImageFont.truetype(str(FONT), 28)
    ruby_metrics = {}
    for row in summary['ruby_font']['mapping']:
        tile, details = baseline_glyph(ruby_face, row['char'], cell=30, sample_width=30, details=True)
        quantized = Image.frombytes('L', tile.size, bytes((lookup[v] for v in tile.tobytes())))
        index = row['index']
        ruby_image.paste(quantized, (index % 16 * 30, index // 16 * 30))
        ruby_metrics[str(index)] = details
        counts['ruby_glyphs'] += 1
    fonts['RUBYFILE'] = ruby[:1042] + ruby_image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    assert fonts['FONTMARU'][:PIXELS] == prior['FONTMARU'][:PIXELS]
    assert fonts['RUBYFILE'][:1042] == prior['RUBYFILE'][:1042]
    assert fonts['SOFKEY'] == prior['SOFKEY'] and fonts['UNICODE_SJIS'] == prior['UNICODE_SJIS']
    index, pack = pack_archive(entries, fonts)
    payload[PREFIX + 'FONTDATA.BIN'] = index
    payload[PREFIX + 'FONTDATA.ARC'] = pack
    baseline = {'version': '0.3.1', 'base_version': '0.3.0', 'main': typography(str(FONT), 55), 'ruby': typography(str(FONT), 28), 'native_consumer': 'A32 core 0x54EB0: source quad width30 for index<=255, otherwise60; source height60; advance30/60.', 'main_cell': [60, 60], 'ruby_cell': [30, 30], 'placement': 'One baseline per font; left side bearings and advance preserved; half-width outlines fit the actual 30px source quad.', 'counts': dict(counts), 'font_size_and_text_rectangles_unchanged': True, 'script_and_exefs_payloads_unchanged': True, 'runtime_tested': False, 'previous_feedback': 'v0.3.0: comma/period centered vertically and glyphs moved independently according to ink height.'}
    report = json.loads(extras['校验报告.json'])
    report['patch_version'] = '0.3.1'
    report['baseline_repair'] = baseline
    extras['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
    extras['基线与标点位置修复.json'] = json.dumps(baseline, ensure_ascii=False, indent=2).encode('utf-8')
    extras['SHA256SUMS.txt'] = ''.join((sha(value) + '  ' + name + '\n' for name, value in payload.items())).encode('ascii')
    extras['安装说明.txt'] = extras['安装说明.txt'].decode('utf-8').replace('v0.3.0', 'v0.3.1').encode('utf-8') + _ptp_config.value('text_data_650fbd4e64').encode('utf-8')
    summary.update(font_sha256=sha(fonts['FONTMARU']), unicode_sha256=sha(fonts['UNICODE_SJIS']), baseline_layout=baseline)
    summary['ruby_font'].update(baseline_layout=True, baseline=baseline['ruby']['baseline'])
    (OUT / 'font_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'glyph_placement.json').write_text(json.dumps({'main': metrics, 'ruby': ruby_metrics}, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'proof.json').write_text(json.dumps(baseline, ensure_ascii=False, indent=2), encoding='utf-8')
    for name, blob in fonts.items():
        (OUT / name).write_bytes(blob)
    (OUT / 'fullscreen_edits.json').write_bytes((WORK / 'repair_v0.3.0/fullscreen_edits.json').read_bytes())
    target = WORK / '死神と少女_简体中文修复候选_v0.3.1_适用1.0.2.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as package:
        for name, blob in {**payload, **extras}.items():
            package.writestr(name, blob)
    with zipfile.ZipFile(target) as package:
        assert package.testzip() is None
        assert all((package.read(name) == blob for name, blob in payload.items()))
    print(json.dumps({'archive': str(target), 'archive_sha256': sha(target.read_bytes()), 'archive_bytes': target.stat().st_size, 'baseline': baseline}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    build()
