"""Add three missing characters from the same official font family for approval."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
import hashlib
import io
import json
from pathlib import Path
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from PIL import ImageFont
WORK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORK / 'scripts'))
from fetch_font_reselection import github_file, DEST
from inspect_baseline import progress
manifest = json.loads((DEST / '来源与校验.json').read_text(encoding='utf-8'))
commit = next((item['source_ref'] for item in manifest['files'] if item['path'].endswith('IBMPlexSansSC-Regular.ttf')))
folder = 'packages/plex-sans-jp/fonts/complete/ttf/unhinted'
for name in ('IBMPlexSansJP-Regular.ttf', 'license.txt'):
    target = DEST / 'IBMPlexSansJP' / name
    if not target.exists():
        github_file('IBM/plex', f'{folder}/{name}', commit, target)
base_path = DEST / 'IBMPlexSansSC/IBMPlexSansSC-Regular.ttf'
donor_path = DEST / 'IBMPlexSansJP/IBMPlexSansJP-Regular.ttf'
out_dir = DEST / 'IBMPlexSansSC/derived'
out_dir.mkdir(exist_ok=True)
output = out_dir / 'KamigamiFontPreviewA-Regular.ttf'
base = TTFont(base_path)
donor = TTFont(donor_path)
assert base['head'].unitsPerEm == donor['head'].unitsPerEm
donor_set = donor.getGlyphSet()
source_cmap = donor.getBestCmap()
target_cmap = base.getBestCmap()
glyph_order = list(base.getGlyphOrder())
added = []
for ch in '♪長馬':
    assert ord(ch) not in target_cmap
    assert ord(ch) in source_cmap
    source_name = source_cmap[ord(ch)]
    target_name = f'kamigami_preview_{ord(ch):04X}'
    recording = DecomposingRecordingPen(donor_set)
    donor_set[source_name].draw(recording)
    pen = TTGlyphPen(None)
    recording.replay(pen)
    base['glyf'][target_name] = pen.glyph()
    base['hmtx'][target_name] = donor['hmtx'][source_name]
    glyph_order.append(target_name)
    for table in base['cmap'].tables:
        if table.isUnicode() and table.format in (4, 12):
            table.cmap[ord(ch)] = target_name
    added.append({'character': ch, 'codepoint': f'U+{ord(ch):04X}', 'source_glyph': source_name, 'target_glyph': target_name, 'metrics': donor['hmtx'][source_name]})
base.setGlyphOrder(glyph_order)
family = 'Kamigami Font Preview A'
replacements = {1: family, 2: 'Regular', 3: 'KamigamiFontPreviewA-Regular-20261206', 4: family + ' Regular', 6: 'KamigamiFontPreviewA-Regular', 16: family, 17: 'Regular'}
for record in base['name'].names:
    if record.nameID in replacements:
        record.string = replacements[record.nameID].encode(record.getEncoding())
if output.exists():
    raise FileExistsError(output)
base.save(output)
base.close()
donor.close()
sample = '春夏秋冬花月星空物語，。？！……——「」约定的学园，结衣的故事。'
for size in (24, 32, 48, 96):
    before = ImageFont.truetype(str(base_path), size)
    after = ImageFont.truetype(str(output), size)
    for ch in sample:
        a, pa = before.getmask2(ch, mode='L', anchor='ls')
        b, pb = after.getmask2(ch, mode='L', anchor='ls')
        assert pa == pb and a.size == b.size and (bytes(a) == bytes(b)), (ch, size)
        assert before.getlength(ch) == after.getlength(ch)
with TTFont(output) as verified:
    assert all((ord(ch) in verified.getBestCmap() for ch in '♪長馬'))
report = {'date': '2026-12-06', 'derived_font': str(output), 'base_font': str(base_path), 'donor_font': str(donor_path), 'added_glyphs': added, 'unchanged_sample_rasters_verified_at_sizes': [24, 32, 48, 96], 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'native_font_bake_completed': False, 'approved': False, 'license_locations': [str(DEST / 'IBMPlexSansSC/LICENSE.txt'), str(DEST / 'IBMPlexSansJP/license.txt')]}
(out_dir / '补字来源与验证.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
progress(_ptp_config.value('text_data_cb0b884789'))
print(json.dumps(report, ensure_ascii=False, indent=2))
