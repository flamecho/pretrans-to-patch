"""Independently reopen spacing v0.3.1 and compare every prior payload byte."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b55e1740dd as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import zipfile
WORK = Path(__file__).resolve().parent
OUT = WORK / 'spacing0_v031_20261205'
sys.path[:0] = [str(WORK), _ptp_config.value('input_5f3e9a5fe4'), _ptp_config.value('input_4ee372588f'), _ptp_config.value('input_0979fdb305')]
from verify_switch_patch_zip import verify as generic_verify
from bws_ffu_font import read_uf, utf8key
from ghp_native_renderer import Renderer
from cpk import CPK

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(root, name):
    return json.loads((root / name).read_text(encoding='utf-8'))

def apply_ips(source, patch):
    assert patch[:5] == b'PATCH' and patch[-3:] == b'EOF'
    output = bytearray(source)
    cursor, end, count = (5, 0, 0)
    while cursor < len(patch) - 3:
        offset = int.from_bytes(patch[cursor:cursor + 3], 'big') - 256
        size = int.from_bytes(patch[cursor + 3:cursor + 5], 'big')
        cursor += 5
        assert 0 < size and end <= offset and (offset + size <= len(source))
        output[offset:offset + size] = patch[cursor:cursor + size]
        cursor += size
        end = offset + size
        count += 1
    assert cursor == len(patch) - 3
    return (bytes(output), count)

def main():
    record = load(OUT, 'release_record.json')
    previous = load(WORK, 'release_record.json')
    archive, baseline = (Path(record['archive']), Path(previous['archive']))
    assert sha(archive.read_bytes()) == record['sha256']
    assert sha(baseline.read_bytes()) == record['predecessor_sha256']
    generic = generic_verify(archive, 'SHA256SUMS.txt', ['atmosphere/'])
    original = (WORK / 'main.flat').read_bytes()
    identity = load(OUT, 'spacing_change_manifest.json')
    layout = load(OUT, 'native_layout_verification.json')
    assert layout['status'] == 'PASS' and layout['failures'] == 0
    assert layout['candidate_image_sha256'] == identity['candidate_image_sha256']
    expected_cpk_names = {f'atmosphere/contents/01002AB02254C000/romfs/{name}.CPK' for name in ('STORY_01', 'STORY_02', 'SYSTEM')}
    native_count = glyph_count = 0
    with zipfile.ZipFile(archive) as final, zipfile.ZipFile(baseline) as old:
        names = final.namelist()
        assert len(names) == len({name.casefold() for name in names})
        assert final.testzip() is None
        actual_cpk_names = {name for name in names if name.startswith('atmosphere/') and name.endswith('.CPK')}
        assert actual_cpk_names == expected_cpk_names
        for name in expected_cpk_names:
            assert final.read(name) == old.read(name)
        new_ips, = [name for name in names if name.startswith('atmosphere/') and name.endswith('.ips')]
        assert new_ips == f"atmosphere/exefs_patches/GHP_zh_031/{previous['summary']['build_id']}.ips"
        old_ips, = [name for name in old.namelist() if name.startswith('atmosphere/') and name.endswith('.ips')]
        old_image, _ = apply_ips(original, old.read(old_ips))
        new_image, ips_records = apply_ips(original, final.read(new_ips))
        assert sha(old_image) == identity['baseline_image_sha256']
        assert sha(new_image) == identity['candidate_image_sha256']
        assert new_image == (OUT / 'main.spacing0.flat').read_bytes()
        reversed_image = bytearray(new_image)
        allowed = set()
        for edit in identity['native_instruction_changes']:
            at = edit['offset']
            assert old_image[at:at + 4].hex() == edit['before_hex']
            assert new_image[at:at + 4].hex() == edit['after_hex']
            reversed_image[at:at + 4] = bytes.fromhex(edit['before_hex'])
            allowed.update(range(at, at + 4))
        assert reversed_image == old_image
        assert all((at in allowed for at, (a, b) in enumerate(zip(old_image, new_image)) if a != b))
        for row in load(WORK, 'reviewed_native_translations.json'):
            at = row['offset']
            assert new_image[at:at + row['bytes']].split(b'\x00', 1)[0].decode('utf-8') == row['translation']
            native_count += 1
        for name in old.namelist():
            if not name.startswith('atmosphere/') and name not in ('安装说明.txt', '校验报告.json', 'SHA256SUMS.txt'):
                assert final.read(name) == old.read(name)
        readback = OUT / 'package_readback'
        readback.mkdir(exist_ok=True)
        system = readback / 'SYSTEM.CPK'
        system.write_bytes(final.read('atmosphere/contents/01002AB02254C000/romfs/SYSTEM.CPK'))
    container = CPK(str(system))
    try:
        fonts = {label: container.raw(next((e for e in container.entries if e['name'] == 'WINDOW/FONT/' + label + '.ffu'))) for label in ('advfont', 'sysfont')}
    finally:
        container.f.close()
    required = load(WORK, 'required_characters.json')
    for label, blob in fonts.items():
        assert sha(blob) == identity['frozen_inputs']['fonts/' + label + '.ffu']
        font = read_uf(blob)
        assert all((utf8key(char) in font.mapping for char in required))
        setting = load(WORK / 'fonts', label + '.json')
        for sample in setting['font']['sample_records']:
            w, h, pixels = font.glyphs[font.mapping[utf8key(sample['character'])]]
            assert sha(struct.pack('>BBHI', w, h, len(pixels), 0) + pixels) == sample['sha256']
            glyph_count += 1
    renderer = Renderer(new_image, fonts)
    preview = load(WORK / 'body_spacing_preview_20261205', '字距0候选_原生度量.json')
    for case in preview['native_cases']:
        actual = renderer.render(case['after']['text'], call_site=int(case['call_site'], 16))
        assert actual == case['after']
    for name, expected in identity['frozen_inputs'].items():
        assert sha((WORK / name).read_bytes()) == expected
    result = {'status': 'PASS', 'archive': str(archive), 'sha256': record['sha256'], 'bytes': record['bytes'], 'generic_zip': generic, 'unchanged_cpks': 3, 'wording_controls_soft_breaks_tables_fonts_unchanged': True, 'approved_spacing_preview_cases_identical': len(preview['native_cases']), 'approved_font_sample_records': glyph_count, 'required_font_characters': len(required), 'native_translations_preserved': native_count, 'ips_records': ips_records, 'changed_native_instructions': len(identity['native_instruction_changes']), 'native_image_delta_inverse_exact': True, 'predecessor_preserved': True, 'full_native_layout': layout, 'runtime_tested': False}
    (OUT / 'final_verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
