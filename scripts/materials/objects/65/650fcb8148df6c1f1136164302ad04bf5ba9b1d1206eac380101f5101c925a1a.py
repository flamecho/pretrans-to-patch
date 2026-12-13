"""Exercise only this build's original CPU font loader and display consumer."""
import hashlib
import argparse
import json
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK.parent / 'tools'))
from verify_beasts_wrap import BeastsRenderer

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample-dir', type=Path, default=WORK / 'font_preview_v1')
    args = parser.parse_args()
    image = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    expected = '83a298c6e57520bbb7347cf7bcfb449ddbf3a4e5000000000000000000000000'
    assert nso[64:96].hex() == expected
    source = WORK / 'font_analysis'
    sample = args.sample_dir.resolve()
    assert sample.is_relative_to(WORK.resolve()) and sample.is_dir()
    names = ['sysfont.ffu', 'advfont.ffu', 'advfont2.ffu']
    renderers = {label: BeastsRenderer(image, [(directory / name).read_bytes() for name in names]) for label, directory in [('original', source), ('candidate', sample)]}
    results = []
    for font_index, name in enumerate(names):
        for size in (28, 48):
            row = {'font': name, 'font_size': size, 'spacing': -3, 'call_site': '0x42704', 'scope': 'Native CPU glyph-placement fixture; system font selection not claimed'}
            for label, renderer in renderers.items():
                result = renderer.render('天地世界王子公主人心', font_index=font_index, font_size=size, spacing=-3, padding=142, call_site=272132)
                assert ''.join((line['text'] for line in result['lines'])) == '天地世界王子公主人心'
                assert result['glyphs'] == 10
                row[label] = result
            assert row['original'] == row['candidate'], (name, size)
            results.append(row)
    report = {'status': 'native_sample_lookup_and_positions_pass', 'runtime_tested': False, 'build_id': expected.upper(), 'font_loader': '0x145150', 'placement_entry': '0xF8E30', 'source_main_sha256': hashlib.sha256(nso).hexdigest(), 'fixtures': results, 'limitation': 'CPU-only; no game launch, active UI choice or GPU rendering claimed'}
    (sample / 'native_preview_check.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Native source font loader and 6 paired placement fixtures PASS; runtime_tested=false')
if __name__ == '__main__':
    main()
