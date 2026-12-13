"""Run only the isolated original A64 font and glyph-placement routines."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_11c317c3c7 as _ptp_config
import sys
from pathlib import Path
WORK = Path(__file__).parent
sys.path[:0] = [str(WORK / 'dependencies'), _ptp_config.value('input_1761f9b9ee'), _ptp_config.value('input_0e81f8178f')]
import hashlib
import json
import struct
from make_font_preview import decode_glyph, SAMPLE
import _lib
_lib.__path__.append(_ptp_config.value('input_fab8ea7685'))
from PIL import Image, ImageDraw, ImageFont
from bws_ffu_font import read_uf, utf8key
from verify_mouju_display import FontCPU
from verify_mouju_prompt_center import PromptCPU
from build_fonts import progress

def main():
    image = (WORK / 'final/main.patched.flat').read_bytes()
    report = json.loads((WORK / 'final/font_report.json').read_text('utf-8'))
    required = report['required_characters']
    proof = {}
    samples = ['花' * 10, '这是中文标点，。！？', '阿尔弗雷德与西尔维奥', 'ヴウガ゛']
    for name, entry in report['fonts'].items():
        blob = (WORK / 'final/fonts' / name).read_bytes()
        face = read_uf(blob)
        cpu = FontCPU(image)
        cpu.load(blob)
        for char in required:
            cpu.decode(char)
            assert cpu.lookup(utf8key(char)) == face.mapping[utf8key(char)], (name, char)
        placer = PromptCPU(image)
        placer.prepare(blob)
        measured = []
        for text in samples:
            _, lines, count = placer.paint(text, 0, 0, 0)
            expected = sum((face.glyphs[face.mapping[utf8key(c)]][0] * 39 / (66 if name.startswith('adv') else 106 if name.startswith('msg') else 33) for c in text))
            assert len(lines) == 1 and count == len(text)
            actual = lines[0][1] - lines[0][0]
            assert abs(expected - actual) < 0.01, (name, text, expected, actual)
            measured.append({'text': text, 'advance': actual, 'formula': expected})
        approved = Path(json.loads((WORK.parent / '解析报告/[NS-JP]猛獣使いと王子様_补译字体排版_20261205/字体方案_系统圆体修订_r2.json').read_text('utf-8'))[name]['sample_ffu'])
        sample = read_uf(approved.read_bytes())
        assert all((face.glyphs[face.mapping[utf8key(c)]] == sample.glyphs[sample.mapping[utf8key(c)]] for c in SAMPLE))
        proof[name] = {'required_native_decode_lookup': len(required), 'samples': measured, 'approved_ten_exact': True, 'sha256': hashlib.sha256(blob).hexdigest(), 'glyphs': len(face.glyphs)}
    font = ImageFont.truetype(_ptp_config.value('input_63546a353a'), 22)
    panel = Image.new('RGB', (1000, 440), '#18212c')
    draw = ImageDraw.Draw(panel)
    draw.text((20, 15), '完整字库回读｜姓名输入字形合成与中文标点', font=font, fill='white')
    for row, name in enumerate(proof):
        draw.text((20, 80 + row * 110), name, font=font, fill='white')
        x = 250
        for c in 'ヴウガ゛，。！？':
            im = decode_glyph((WORK / 'final/fonts' / name).read_bytes(), c)
            im.thumbnail((78, 85))
            panel.paste(im, (x, 65 + row * 110), im)
            x += 87
    destination = WORK.parent / '解析报告/[NS-JP]猛獣使いと王子様_补译字体排版_20261205/完整字库_补字与标点回读.png'
    panel.save(destination)
    (WORK / 'final/native_font_verification.json').write_text(json.dumps({'fonts': proof, 'runtime_tested': False}, ensure_ascii=False, indent=2), 'utf-8')
    progress('三套最终字库均通过原版A64加载、UTF-8解码和全部必需字符查找；字形推进公式与原版CPU排字一致，确认十字样本记录未变。')
if __name__ == '__main__':
    main()
