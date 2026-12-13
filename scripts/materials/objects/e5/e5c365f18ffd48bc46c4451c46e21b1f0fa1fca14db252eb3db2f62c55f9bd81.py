from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import hashlib
import json
import sys
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_086c2db317'))
LAYOUT = WORK / 'layout_v107'
RELEASE = Path(_ptp_config.value('input_3cb0728a57'))
BASELINE = Path(_ptp_config.value('input_a8f6c6e835'))
PATCH_MEMBER = 'atmosphere/exefs_patches/Sullyland_zh_v110/6212E3C0B61DE1F13500FD87CC863F1907C814BB000000000000000000000000.ips'
STORY_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/STORY.cpk'
SYSTEM_MEMBER = 'atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/SYSTEM.cpk'
FONT_FILES = ('advfont.ffu', 'advfont2.ffu', 'sysfont.ffu')
FONT_MEMBERS = {f'WINDOW/FONT/{name}' for name in FONT_FILES}

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def is_han(character: str) -> bool:
    value = ord(character)
    return 13312 <= value <= 19903 or 19968 <= value <= 40959 or 63744 <= value <= 64255

def count_nontransparent(glyph: tuple[int, int, bytes], transparent: int) -> int:
    width, height, packed = glyph
    stride = (width + 7) // 8 * 4
    count = 0
    for y in range(height):
        for x in range(width):
            value = packed[y * stride + x // 2]
            index = value >> 4 if x % 2 == 0 else value & 15
            count += index != transparent
    return count

def main() -> None:
    if sha256(BASELINE.read_bytes()) != '917be617455b5089fc7d06a04d7f899f4265216900ab7e3b49edac5c95c41188':
        raise AssertionError('v1.0.6 baseline package hash mismatch')
    font_audit = json.loads((LAYOUT / 'font_build_audit.json').read_text(encoding='utf-8'))
    final_candidate = json.loads((LAYOUT / 'FINAL_READBACK_AUDIT.json').read_text(encoding='utf-8'))
    coverage = json.loads((WORK / 'font_coverage_audit.json').read_text(encoding='utf-8'))
    required = [row['character'] for row in coverage['required_characters']]
    han = [char for char in required if is_han(char)]
    with zipfile.ZipFile(BASELINE, 'r') as source, zipfile.ZipFile(RELEASE, 'r') as archive:
        if source.testzip() is not None or archive.testzip() is not None:
            raise AssertionError('Baseline or release ZIP CRC failure')
        old_names = source.namelist()
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise AssertionError('Release ZIP contains duplicate members')
        if set(names) != set(old_names):
            raise AssertionError('Release member set differs from the v1.0.6 package')
        if archive.read(STORY_MEMBER) != source.read(STORY_MEMBER):
            raise AssertionError('STORY.cpk changed during the font/marker revision')
        if sha256(archive.read(SYSTEM_MEMBER)) != final_candidate['font_cpk']['output_sha256']:
            raise AssertionError('Packaged SYSTEM.cpk differs from the recorded readback hash')
        if sha256(source.read(SYSTEM_MEMBER)) != '87d0670aa7bb0fa9f2a601f5deb8d4f2712129466c118c961a91a430df6bf7ec':
            raise AssertionError('v1.0.6 SYSTEM.cpk source hash mismatch')
        runtime = {name: archive.read(name) for name in names if name.startswith('atmosphere/') and (not name.endswith('/'))}
        sums_name = 'SHA256SUMS.txt'
        manifest = {}
        for line in archive.read(sums_name).decode('utf-8').splitlines():
            digest, member = (line[:64], line[66:])
            if len(digest) != 64 or member in manifest:
                raise AssertionError('Malformed or duplicate SHA256SUMS entry')
            manifest[member] = digest
        if set(manifest) != set(runtime):
            raise AssertionError('SHA256SUMS does not cover the runtime payload exactly')
        for member, data in runtime.items():
            if sha256(data) != manifest[member]:
                raise AssertionError(f'Runtime payload checksum mismatch: {member}')
        readme_name = next((name for name in names if name.startswith('README_') and name.endswith('.txt')))
        readme = archive.read(readme_name).decode('utf-8')
        if 'v1.0.7' not in readme or '1.05' not in readme or 'runtime_tested: false' not in readme:
            raise AssertionError('README version or validation status is incorrect')
        font_sources = archive.read('FONT_SOURCES_AND_LICENSES.txt').decode('utf-8')
        for token in ('Source Han Sans', '寒蝉全圆体', '霞鹜975黑体', 'OFL-1.1', '1.05倍'):
            if token not in font_sources:
                raise AssertionError(f'Font source/licensing notes omit: {token}')
        cpk_path = LAYOUT / 'build' / 'verification_SYSTEM.cpk'
        cpk_path.write_bytes(archive.read(SYSTEM_MEMBER))
        ips = archive.read(PATCH_MEMBER)
        package_sha = sha256(RELEASE.read_bytes())
    tools = Path(_ptp_config.value('input_d76fc32c92'))
    sys.path.insert(0, str(tools / '_lib'))
    from cri_cpk_reader import CPK
    import uf_font
    src_cpk_path = LAYOUT / 'build' / 'source_SYSTEM.cpk'
    source_cpk = CPK(str(src_cpk_path))
    final_cpk = CPK(str(cpk_path))
    try:
        old_entries = {row['name']: row for row in source_cpk.entries}
        new_entries = {row['name']: row for row in final_cpk.entries}
        if set(old_entries) != set(new_entries) or len(new_entries) != 46:
            raise AssertionError('SYSTEM.cpk member inventory mismatch')
        changed = []
        fonts = {}
        for name in old_entries:
            old = source_cpk.raw(old_entries[name])
            new = final_cpk.raw(new_entries[name])
            if old != new:
                changed.append(name)
            if name in FONT_MEMBERS:
                filename = name.rsplit('/', 1)[-1]
                font = uf_font.read_font(new)
                if uf_font.write_font(font) != new:
                    raise AssertionError(f'FFU did not round-trip: {filename}')
                missing = [char for char in required if uf_font.utf8key(char) not in font.mapping]
                if missing:
                    raise AssertionError(f'Missing visible glyph mappings in {filename}: {missing[:10]!r}')
                transparent_candidates = [index for index in range(16) if font.prefix[8 + 4 * index + 3] == 0]
                if len(transparent_candidates) != 1:
                    raise AssertionError(f'Unexpected transparent palette in {filename}')
                blank = [f'U+{ord(char):04X}' for char in han if count_nontransparent(font.glyphs[font.mapping[uf_font.utf8key(char)]], transparent_candidates[0]) == 0]
                if blank:
                    raise AssertionError(f'Blank required Han glyphs in {filename}: {blank[:10]}')
                expected = font_audit['fonts'][filename]['output_sha256']
                if sha256(new) != expected:
                    raise AssertionError(f'Packaged {filename} hash differs from full-font audit')
                fonts[filename] = {'sha256': sha256(new), 'glyphs': len(font.glyphs), 'mappings': len(font.mapping), 'required_characters': len(required), 'required_han': len(han), 'missing_mappings': 0, 'blank_han_glyphs': 0}
        if set(changed) != FONT_MEMBERS:
            raise AssertionError(('Unexpected changed SYSTEM.cpk members', changed))
    finally:
        source_cpk.f.close()
        final_cpk.f.close()
    builder = LAYOUT / 'build_sullyland_v107_release.py'
    namespace = {'__name__': 'sullyland_v107_verified_probe', '__file__': str(builder)}
    exec(compile(builder.read_text(encoding='utf-8'), str(builder), 'exec'), namespace)
    ips_records = namespace['decode_ips'](ips)
    image = namespace['apply_ips']((WORK / 'layout_v104' / 'main_original.bin').read_bytes(), ips_records)
    cpu_probe = namespace['verify_native_text_path'](image)
    if len(cpu_probe['samples']) != 3 or any((sample['processed_start_marker_visible'] or sample['processed_end_marker_visible'] or sample['automatic_wrap_entered'] or (not sample['flattened_visible_text_unchanged']) for sample in cpu_probe['samples'])):
        raise AssertionError('Packaged active dialogue path failed the marker/line-break probe')
    report = {'release': str(RELEASE), 'release_sha256': package_sha, 'release_bytes': RELEASE.stat().st_size, 'zip_members': len(names), 'zip_crc': 'PASS', 'duplicate_members': 0, 'runtime_manifest': 'PASS', 'story_identical_to_v1_0_6': True, 'changed_system_members': sorted(changed), 'fonts': fonts, 'native_cpu_probe': cpu_probe, 'runtime_tested': False}
    (LAYOUT / 'INDEPENDENT_PACKAGE_VERIFICATION.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
