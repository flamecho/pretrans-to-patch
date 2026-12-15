"""Package the translated script, parameter labels, and fonts for Yamiiro."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2d6f900037 as _ptp_config
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
from PIL import ImageFont
from audit_yamiiro import instructions, keyword_records, pak, u16, u32
from yamiiro_address_audit import fields
from yamiiro_cz_font import load_codec, read_cz, read_info
from build_yamiiro_metadata import SETTINGS_TARGET, VOICE_NAMES, rewrite_varstr, varstr_translations
TITLE = '010024F024250000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
VERSION = '0.2.3'
EXEFS_PREFIX = f"atmosphere/exefs_patches/Yamiiro_zh_{VERSION.replace('.', '')}/"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def readjson(path):
    return json.loads(path.read_text('utf-8'))

def combine(work, archive):
    assert (work / 'title.txt').read_text('ascii').strip().upper() == TITLE
    script = work / 'script_ready/SCRIPT.PAK'
    parameter = work / 'script_ready/PARAM.PAK'
    font = work / 'fonts_ready'
    native_ui = readjson(work / 'script_ready/native_ui_proof.json')
    native_ips = work / 'script_ready/native_ui' / f"{native_ui['build_id']}.ips"
    assert sha(native_ips.read_bytes()) == native_ui['ips_sha256']
    summary = {'title_id': TITLE, 'patch_version': VERSION, 'runtime_tested': False, 'source': {k: v for k, v in readjson(work / 'translation_audit.json').items() if k in ('counts', 'script_sha256', 'database_sha256', 'scenes')}, 'source_parameter_sha256': sha((work / 'resources/PARAM.PAK').read_bytes()), 'metadata': readjson(work / 'script_ready/metadata_proof.json'), 'native_ui': native_ui, 'source_font_sha256': {p.name: sha(p.read_bytes()) for p in sorted((work / 'resources/font_switch_1920').glob('*.PAK'))}, 'script': readjson(script.with_name('proof.json')), 'font': readjson(font / 'proof.json')}
    manifest = {PREFIX + 'SCRIPT.PAK': summary['script']['script_sha256']}
    manifest[PREFIX + 'PARAM.PAK'] = sha(parameter.read_bytes())
    manifest.update({PREFIX + 'font_switch_1920/' + k: v for k, v in summary['font']['pak_sha256'].items()})
    manifest[EXEFS_PREFIX + native_ips.name] = sha(native_ips.read_bytes())
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=4) as z:
        z.write(script, PREFIX + 'SCRIPT.PAK')
        z.write(parameter, PREFIX + 'PARAM.PAK')
        for file in sorted(font.glob('*.PAK')):
            z.write(file, PREFIX + 'font_switch_1920/' + file.name)
        z.write(native_ips, EXEFS_PREFIX + native_ips.name)
        z.write(script.with_name('glossary_sources.json'), '词典补译来源.json')
        z.write(script.with_name('nameplate_sources.json'), '名札补译来源.json')
        z.write(script.with_name('metadata_sources.json'), '系统与语音显示名补译来源.json')
        z.write(work / 'script_ready/native_ui_sources.json', '原生系统UI补译来源.json')
        z.write(Path(__file__).resolve().parents[1] / 'resources/fonts/OFL.txt', '霞鹜文楷_OFL.txt')
        z.writestr('校验报告.json', json.dumps(summary, ensure_ascii=False, indent=2))
        z.writestr('SHA256SUMS.txt', ''.join((h + '  ' + n + '\n' for n, h in sorted(manifest.items()))))
        z.writestr('安装说明.txt', f"闇色の魔珠 Nintendo Switch 简体中文测试补丁 v{VERSION}\n适用 Title ID {TITLE}{_ptp_config.value('text_data_bea19527b0')}{native_ui['translated_native_strings']}{_ptp_config.value('text_data_65153b5be0')}")

def directory_members(blob):
    d = pak(blob)
    return {name: blob[p:p + n] for name, (p, n) in zip(d['names'], d['entries'])}

def verify(work, output, codec=None):
    if codec:
        load_codec(codec)
    required = set((work / 'script_ready/required_glyphs.txt').read_text('utf-8'))
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist()))
        manifest = {name: digest for digest, name in [x.split('  ', 1) for x in z.read('SHA256SUMS.txt').decode('ascii').splitlines()]}
        assert set(manifest) == {x for x in z.namelist() if x.startswith('atmosphere/')} and len(manifest) == 9
        report = json.loads(z.read('校验报告.json'))
        assert not report['runtime_tested'] and report['title_id'] == TITLE
        assert report['patch_version'] == VERSION
        native_ui = report['native_ui']
        build_id = native_ui['build_id']
        assert native_ui['translated_native_strings'] <= native_ui['native_japanese_c_strings']
        ips_name = EXEFS_PREFIX + build_id + '.ips'
        ips = z.read(ips_name)
        assert sha(ips) == manifest[ips_name] == native_ui['ips_sha256']
        native = (work / 'main.flat').read_bytes()
        assert sha((work / 'main').read_bytes()) == native_ui['source_main_sha256']
        assert (work / 'main').read_bytes()[64:96].hex().upper() == build_id
        from build_yamiiro_native_ui import apply_ips
        patched_native = apply_ips(native, ips)
        native_sources = json.loads(z.read('原生系统UI补译来源.json'))
        assert len(native_sources) == native_ui['translated_native_strings']
        for item in native_sources:
            original = item['source'].encode('utf-8')
            translated = item['translation'].encode('utf-8')
            start = item['offset']
            assert native[start:start + len(original) + 1] == original + b'\x00'
            assert patched_native[start:start + len(original) + 1] == translated + b'\x00' * (len(original) - len(translated) + 1)
        default_name = native_ui['default_name']
        metadata_sources = json.loads(z.read('系统与语音显示名补译来源.json'))
        assert default_name == metadata_sources['default_name']
        assert default_name['source'] == 'リカ' and default_name['translation'] == '莉卡'
        assert default_name['encoding'] == 'UTF-16LE' and default_name['offset'] == 3318240
        default_source = default_name['source'].encode('utf-16le') + b'\x00\x00'
        default_translation = default_name['translation'].encode('utf-16le') + b'\x00\x00'
        start = default_name['offset']
        assert native[start:start + len(default_source)] == default_source
        assert patched_native[start:start + len(default_translation)] == default_translation
        script = z.read(PREFIX + 'SCRIPT.PAK')
        assert sha(script) == manifest[PREFIX + 'SCRIPT.PAK'] == report['script']['script_sha256']
        assert sha((work / 'resources/SCRIPT.PAK').read_bytes()) == report['source']['script_sha256']
        assert script == (work / 'script_ready/SCRIPT.PAK').read_bytes()
        metadata = report['metadata']
        parameter = z.read(PREFIX + 'PARAM.PAK')
        assert sha(parameter) == manifest[PREFIX + 'PARAM.PAK'] == metadata['parameter_sha256']
        source_parameter = (work / 'resources/PARAM.PAK').read_bytes()
        assert sha(source_parameter) == report['source_parameter_sha256'] == metadata['parameter_source_sha256']
        assert parameter == (work / 'script_ready/PARAM.PAK').read_bytes()
        source_param_members = directory_members(source_parameter)
        patched_param_members = directory_members(parameter)
        assert source_param_members.keys() == patched_param_members.keys()
        assert {name for name in source_param_members if source_param_members[name] != patched_param_members[name]} == {'_voice_param'}
        source_voice = source_param_members['_voice_param']
        patched_voice = patched_param_members['_voice_param']
        assert source_voice[:8] == patched_voice[:8] and u32(patched_voice, 0) == len(VOICE_NAMES)
        source_cursor = patched_cursor = 8
        source_voice_names = []
        patched_voice_names = []
        for _ in range(len(VOICE_NAMES)):
            source_end = source_voice.index(0, source_cursor)
            patched_end = patched_voice.index(0, patched_cursor)
            source_name = source_voice[source_cursor:source_end].decode('utf-8')
            patched_name = patched_voice[patched_cursor:patched_end].decode('utf-8')
            assert VOICE_NAMES[source_name] == patched_name
            source_voice_names.append(source_name)
            patched_voice_names.append(patched_name)
            source_cursor = source_end + 1
            patched_cursor = patched_end + 1
        assert source_cursor == metadata['voice_parameter_tail_offset']
        assert patched_voice[patched_cursor:] == source_voice[source_cursor:]
        assert sha(source_voice[source_cursor:]) == metadata['voice_parameter_tail_sha256_before']
        assert sha(patched_voice[patched_cursor:]) == metadata['voice_parameter_tail_sha256_after']
        assert len(source_voice_names) == len(patched_voice_names) == 11
        refs, counts, calls, _, labels = fields(script)
        assert len(refs) == 602 and len(labels) == 123 and (len(calls) == 62)
        script_members = directory_members(script)
        translations = varstr_translations((work / 'resources/SCRIPT.PAK').read_bytes())
        assert len(translations) == metadata['chapter_and_special_titles'] == 67
        assert rewrite_varstr(script_members['_varstr'], translations) == script_members['_varstr']
        script_directory = pak(script)
        varset_name = next((name for name in script_directory['names'] if name.startswith('_varset')))
        varset = script_members[varset_name]
        setting_values = []
        for pos, length, opcode, flags in instructions(varset):
            if (opcode, flags) != (126, 1):
                continue
            count = u16(varset, pos + 10)
            value_at = pos + 12
            setting_values.append(varset[value_at:value_at + count * 2].decode('utf-16le'))
        assert setting_values.count(SETTINGS_TARGET) == metadata['translated_settings_rows'] == 3
        words = keyword_records(script, pak(script))
        provenance = json.loads(z.read('词典补译来源.json'))
        assert len(words) == len(provenance) == 95
        assert len(json.loads(z.read('名札补译来源.json'))) == 74
        assert len(metadata_sources['chapter_and_special_titles']) == 67
        assert len(metadata_sources['voice_names']) == 11
        for record, source in zip(words, provenance):
            assert record['id'] == source['id'] and source['provenance']
            for k in ('term', 'category', 'description'):
                assert record[k] == source['localized_' + k]
        fontsets = {}
        glyph_checks = 0
        fm = PREFIX + 'font_switch_1920/'
        info = z.read(fm + 'FONT__INFO.PAK')
        assert sha(info) == manifest[fm + 'FONT__INFO.PAK']
        assert report['font']['required_characters'] == len(required) == native_ui['required_glyphs']
        assert metadata['required_glyphs'] <= len(required)
        for name, blob in directory_members(info).items():
            size, cell, count, shape, draw_info, glyph_codes, _ = read_info(blob)
            assert name == f'info{size}'
            indices = [glyph_codes[ord(c)] for c in sorted(required) if not c.isspace()]
            assert min(indices) > 0 and len(indices) == len(set(indices))
            fontsets[size] = (cell, count, indices, draw_info, glyph_codes)
        source_font = Path(__file__).resolve().parents[1] / 'resources/fonts/LXGWWenKai-Regular.ttf'
        for size, (cell, count, indices, draw_info, glyph_codes) in fontsets.items():
            metrics = ImageFont.truetype(str(source_font), size)
            for char in required:
                if char.isspace():
                    continue
                _, top, _, _ = metrics.getbbox(char, anchor='ls')
                glyph_index = glyph_codes[ord(char)]
                assert draw_info[glyph_index * 3 + 2] == top + size, (size, char, draw_info[glyph_index * 3 + 2], top + size)
        count = 0
        style_digests = {}
        for name in sorted(manifest):
            if not name.startswith(fm) or name.endswith('/FONT__INFO.PAK'):
                continue
            face = name.removeprefix(fm).removesuffix('.PAK')
            blob = z.read(name)
            assert sha(blob) == manifest[name] == report['font']['pak_sha256'][face + '.PAK']
            for fname, cz in directory_members(blob).items():
                size = int(''.join((c for c in fname if c.isascii() and c.isdecimal())))
                cell, glyphs, indices, _, _ = fontsets[size]
                prefix, image, _ = read_cz(cz)
                assert (glyphs + 99) // 100 * cell <= image.height
                visible = min((i for i in range(256) if prefix[len(prefix) - 1024 + 4 * i + 3]))
                pixel_hash = hashlib.sha256()
                for i in indices:
                    x = i % 100 * cell
                    y = i // 100 * cell
                    tile = image.crop((x, y, x + cell, y + cell))
                    assert tile.getextrema()[1] >= visible, (fname, i)
                    pixel_hash.update(tile.tobytes())
                    glyph_checks += 1
                style_digests.setdefault(size, {})[face] = pixel_hash.hexdigest()
                count += 1
    assert count == 65 and len(fontsets) == 13
    expected_faces = {'FONT_GOTHIC1', 'FONT_GOTHIC2', 'FONT_GOTHIC3', 'FONT_MINCHO', 'FONT_MODERN'}
    assert all((set(faces) == expected_faces and len(set(faces.values())) == 1 for faces in style_digests.values()))
    receipt = {'zip_sha256': sha(output.read_bytes()), 'zip_bytes': output.stat().st_size, 'romfs_files': 8, 'body': 25139, 'choices': 63, 'glossary': len(words), 'images': count, 'glyph_checks': glyph_checks, 'jumps': len(refs), 'labels': len(labels), 'scene_calls': len(calls), 'nameplates': 74, 'chapter_titles': 67, 'voice_names': len(patched_voice_names), 'settings_rows': setting_values.count(SETTINGS_TARGET), 'native_ui_strings': native_ui['translated_native_strings'], 'native_japanese_c_strings': native_ui['native_japanese_c_strings'], 'exefs_ips': ips_name, 'font_faces': len(expected_faces), 'font_style_pixel_match_sizes': len(style_digests), 'runtime_tested': False}
    (work / 'zip_verification.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Final ZIP static readback PASS', receipt, flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('--codec', type=Path)
    p.add_argument('--verify-only', action='store_true')
    a = p.parse_args()
    if not a.verify_only:
        combine(a.work, a.archive)
    verify(a.work, a.archive, a.codec)
