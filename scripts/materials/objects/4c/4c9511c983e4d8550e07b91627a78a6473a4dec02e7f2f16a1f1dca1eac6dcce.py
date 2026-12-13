"""Update only the system-font preview after the user's family change."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime
import hashlib
import json
from pathlib import Path
from make_font_preview import WORK, ROOT, REPORT, FONTS, SAMPLE, UF, read_uf, write_uf, utf8key, TTFont, bake_glyph_round, decode_glyph, metrics, fingerprint, panel

def main():
    output_dir = WORK / 'preview-system-round-r2'
    output_dir.mkdir(exist_ok=False)
    source = WORK / 'source/members/SYSTEM.cpk/window/font/sysfont.ffu'
    font_path = FONTS / 'ChillRoundFBold.otf'
    original = source.read_bytes()
    old = read_uf(original)
    face = UF(old.header, old.prefix, old.footer, list(old.glyphs), dict(old.mapping))
    required = set(json.loads((REPORT / '字形预检候选集合.json').read_text('utf-8'))['characters'])
    with TTFont(font_path) as ttf:
        cmap = ttf.getBestCmap()
        assert ttf['OS/2'].usWeightClass == 700
        assert not {ord(c) for c in required} - set(cmap)
    spec = {'font': font_path.name, 'family': '寒蝉全圆体', 'weight': 700, 'raster_size': 30, 'baseline': 27, 'embolden': 0, 'outline': 0, 'description': '原版系统小字 → 寒蝉全圆体 Bold 700，保留原字格尺寸，无新增外描边'}
    palette = [tuple(old.prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
    for char in SAMPLE:
        index = face.mapping[utf8key(char)]
        width, height, _ = face.glyphs[index]
        pixels = bake_glyph_round(char, font_path, width, height, palette, raster_size=spec['raster_size'], baseline=spec['baseline'], embolden=0, outline=0, centering='advance', supersample=4)
        face.glyphs[index] = (width, height, pixels)
    payload = write_uf(face)
    sample_file = output_dir / 'sysfont.ffu'
    with sample_file.open('xb') as stream:
        stream.write(payload)
    actual = read_uf(sample_file.read_bytes())
    assert write_uf(actual) == payload
    assert actual.mapping == old.mapping
    assert actual.prefix == old.prefix and actual.footer == old.footer
    changed = {old.mapping[utf8key(c)] for c in SAMPLE}
    assert len(changed) == 10
    assert all((a == b for index, (a, b) in enumerate(zip(old.glyphs, actual.glyphs, strict=True)) if index not in changed))
    for c in SAMPLE:
        assert decode_glyph(original, c).size == decode_glyph(payload, c).size == (30, 33)
    image = REPORT / '十字对比_sysfont_寒蝉全圆Bold700_r2_20261205.png'
    assert not image.exists()
    panel('sysfont.ffu', spec, original, payload, destination=image)
    proof = {'sample': SAMPLE, 'user_request': '系统也用寒蝉全圆', 'approval_status': 'awaiting revised ten-glyph preview approval', 'spec': spec, 'original_sha256': fingerprint(source), 'font_file': str(font_path), 'font_sha256': fingerprint(font_path), 'sample_ffu': str(sample_file), 'sample_ffu_sha256': fingerprint(sample_file), 'preview': str(image), 'preview_sha256': fingerprint(image), 'preflight_candidate_characters': len(required), 'missing_preflight_characters': 0, 'sample_records_changed': 10, 'other_glyphs_unchanged': True, 'runtime_tested': False, 'characters': {c: {'original': metrics(decode_glyph(original, c)), 'candidate': metrics(decode_glyph(payload, c)), 'native_record_sha256': hashlib.sha256(actual.glyphs[actual.mapping[utf8key(c)]][2]).hexdigest()} for c in SAMPLE}}
    proof_file = REPORT / '系统寒蝉全圆_r2_十字字形核验.json'
    with proof_file.open('x', encoding='utf-8') as stream:
        json.dump(proof, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    old_proof = json.loads((REPORT / '十字预览字形核验.json').read_text('utf-8'))
    selection = {'state': 'awaiting revised preview approval', 'user_system_family_choice': '寒蝉全圆体', 'advfont1.ffu': old_proof['fonts']['advfont1.ffu'], 'msgfont.ffu': old_proof['fonts']['msgfont.ffu'], 'sysfont.ffu': proof, 'superseded_system_candidate': '思源宋体 Heavy 900 + 0.25px; historical preview retained'}
    with (REPORT / '字体方案_系统圆体修订_r2.json').open('x', encoding='utf-8') as stream:
        json.dump(selection, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    license_file = FONTS / '来源与授权.md'
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    with license_file.open('a', encoding='utf-8') as stream:
        stream.write(f"\n\n## 当前方案修订：系统也改用寒蝉全圆体\n\n- 记录时间：{stamp}{_ptp_config.value('text_data_2d7763fde2')}" + fingerprint(font_path) + _ptp_config.value('text_data_e78a8ce4b4'))
    with (REPORT / '阶段报告_待字体确认.md').open('a', encoding='utf-8') as stream:
        stream.write(_ptp_config.value('text_data_88aecacd75'))
    for log in (REPORT / '进度.md', Path(_ptp_config.value('input_53264c795c'))):
        with log.open('a', encoding='utf-8') as stream:
            stream.write(f"\n- {stamp}{_ptp_config.value('text_data_25699bde8a')}")
    print('SYSTEM ROUND PREVIEW', image)
    print('SAMPLE', len(changed), 'PREFLIGHT', len(required), 'MISSING', 0)
if __name__ == '__main__':
    main()
