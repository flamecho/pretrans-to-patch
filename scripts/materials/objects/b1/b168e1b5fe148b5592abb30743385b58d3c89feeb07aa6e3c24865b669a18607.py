"""Translate name, chapter, voice, and settings metadata for Yamiiro."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2d6f900037 as _ptp_config
import hashlib
import json
from pathlib import Path
import re
import struct
from audit_yamiiro import pak, instructions, u16
from yamiiro_names import NAMES
from yamiiro_repack_proof import rewrite, repack
ROUTES = _ptp_config.value('routes_7fe5c760b6')
MAIN_SECTIONS = _ptp_config.value('main_sections_3cd884195a')
SPECIAL = _ptp_config.value('special_ccd03612b3')
VOICE_NAMES = _ptp_config.value('voice_names_b27e2b533e')
SETTINGS_SOURCE = '全てOFF\n全てON\nキャンセル'
SETTINGS_TARGET = '全部都关闭\n全部开启\n取消'

def chapter(chapter_number, section_number):
    numbers = {1: '一', 2: '二', 3: '三', 4: '四', 5: '五'}
    return f'第{numbers[chapter_number]}章第{numbers[section_number]}节'

def varstr_translations(raw):
    directory = pak(raw)
    start, size = directory['entries'][directory['names'].index('_varstr')]
    data = raw[start:start + size]
    translations = {}
    for pos, length, opcode, flags in instructions(data):
        if (opcode, flags) != (29, 1):
            continue
        key_size = struct.unpack_from('<h', data, pos + 6)[0]
        assert key_size < 0
        key_length = -key_size
        key = data[pos + 8:pos + 8 + key_length].decode('utf-8')
        value_at = pos + 9 + key_length
        assert data[value_at:value_at + 2] == b'\xc9\x00'
        value_length = u16(data, value_at + 2)
        value_start = value_at + 4
        value_end = value_start + value_length * 2
        assert data[value_end:value_end + 2] == b'\x00\x00'
        source = data[value_start:value_end].decode('utf-16le')
        if key in SPECIAL:
            target = SPECIAL[key]
        elif key == 'main_chend_bad':
            target = '终章\u3000坏结局'
        elif key in MAIN_SECTIONS:
            target = MAIN_SECTIONS[key]
        else:
            match = re.fullmatch('rt_(carol|fin|grain|silva|victor)_chend_(bad|happy)', key)
            if match:
                ending = '坏结局' if match[2] == 'bad' else '好结局'
                target = f'{ROUTES[match[1]]}\u3000终章\u3000{ending}'
            else:
                match = re.fullmatch('rt_(carol|fin|grain|silva|victor)_ch(\\d+)_sec(\\d+)(?:_\\d+)?', key)
                assert match, key
                target = f'{ROUTES[match[1]]}\u3000{chapter(int(match[2]), int(match[3]))}'
        assert key not in translations
        translations[key] = {'source': source, 'translation': target}
    assert len(translations) == 67
    return translations

def rewrite_varstr(data, translations):
    output = bytearray()
    seen = set()
    for pos, length, opcode, flags in instructions(data):
        if (opcode, flags) != (29, 1):
            output.extend(data[pos:pos + (length + 1 & ~1)])
            continue
        key_size = struct.unpack_from('<h', data, pos + 6)[0]
        assert key_size < 0
        key_length = -key_size
        key = data[pos + 8:pos + 8 + key_length].decode('utf-8')
        if key not in translations:
            output.extend(data[pos:pos + (length + 1 & ~1)])
            continue
        value_at = pos + 9 + key_length
        value_length = u16(data, value_at + 2)
        value_start = value_at + 4
        value_end = value_start + value_length * 2
        assert data[value_end:value_end + 2] == b'\x00\x00'
        old_value = data[value_start:value_end].decode('utf-16le')
        target = translations[key]['translation']
        assert old_value in (translations[key]['source'], target), (key, old_value, target)
        prefix = data[pos:value_at + 2]
        suffix = data[value_end + 2:pos + length]
        new_text = target.encode('utf-16le')
        command = bytearray(prefix + struct.pack('<H', len(target)) + new_text + b'\x00\x00' + suffix)
        struct.pack_into('<H', command, 0, len(command))
        output.extend(command)
        if len(command) & 1:
            output.append(0)
        seen.add(key)
    assert seen == set(translations)
    result = bytes(output)
    assert len(list(instructions(result))) == len(list(instructions(data)))
    return result

def varset_replacements(raw, member_name):
    directory = pak(raw)
    start, size = directory['entries'][directory['names'].index(member_name)]
    data = raw[start:start + size]
    replacements = {}
    for pos, length, opcode, flags in instructions(data):
        if (opcode, flags) != (126, 1):
            continue
        count_at = pos + 10
        count = u16(data, count_at)
        text_start = count_at + 2
        text_end = text_start + count * 2
        assert data[text_end:text_end + 2] == b'\x00\x00'
        source = data[text_start:text_end].decode('utf-16le')
        if source not in (SETTINGS_SOURCE, SETTINGS_TARGET):
            continue
        prefix = data[pos:count_at]
        target_data = SETTINGS_TARGET.encode('utf-16le')
        command = bytearray(prefix + struct.pack('<H', len(SETTINGS_TARGET)) + target_data + b'\x00\x00')
        struct.pack_into('<H', command, 0, len(command))
        if len(command) & 1:
            command.append(0)
        replacements[pos] = bytes(command)
    assert len(replacements) == 3
    return replacements

def rewrite_voice_param(raw, source_names):
    count = struct.unpack_from('<I', raw)[0]
    assert count == len(source_names) == len(VOICE_NAMES)
    cursor = 8
    values = []
    for _ in range(count):
        end = raw.index(0, cursor)
        source = raw[cursor:end].decode('utf-8')
        assert source in source_names and source in VOICE_NAMES
        values.append({'source': source, 'translation': VOICE_NAMES[source]})
        cursor = end + 1
    result = raw[:8] + b''.join((item['translation'].encode('utf-8') + b'\x00' for item in values)) + raw[cursor:]
    return (result, values, cursor)

def main():
    work = Path(__file__).resolve().parents[1] / _ptp_config.value('input_2e2c258993')
    script_path = work / 'script_ready/SCRIPT.PAK'
    script = script_path.read_bytes()
    script_directory = pak(script)
    varstr_index = script_directory['names'].index('_varstr')
    varstr_start, varstr_size = script_directory['entries'][varstr_index]
    source_script = (work / 'resources/SCRIPT.PAK').read_bytes()
    translated_varstr = varstr_translations(source_script)
    translated_varstr_bytes = rewrite_varstr(script[varstr_start:varstr_start + varstr_size], translated_varstr)
    varset_name = next((name for name in script_directory['names'] if name.startswith('_varset')))
    replacements = varset_replacements(script, varset_name)
    updated_script, relocation = rewrite(script, [], additional={'_varstr': translated_varstr_bytes}, instruction_replacements={varset_name: replacements})
    after_directory = pak(updated_script)
    assert script_directory['names'] == after_directory['names']
    for name, (before_start, before_size), (after_start, after_size) in zip(script_directory['names'], script_directory['entries'], after_directory['entries']):
        if name in (varset_name, '_varstr', '_scr_label'):
            continue
        assert script[before_start:before_start + before_size] == updated_script[after_start:after_start + after_size], name
    after_varstr_index = after_directory['names'].index('_varstr')
    after_varstr_start, after_varstr_size = after_directory['entries'][after_varstr_index]
    after_varstr = updated_script[after_varstr_start:after_varstr_start + after_varstr_size]
    assert rewrite_varstr(after_varstr, translated_varstr) == after_varstr
    after_varset_start, after_varset_size = after_directory['entries'][after_directory['names'].index(varset_name)]
    after_varset = updated_script[after_varset_start:after_varset_start + after_varset_size]
    settings_values = []
    for pos, length, opcode, flags in instructions(after_varset):
        if (opcode, flags) != (126, 1):
            continue
        count = u16(after_varset, pos + 10)
        value_start = pos + 12
        settings_values.append(after_varset[value_start:value_start + count * 2].decode('utf-16le'))
    assert settings_values.count(SETTINGS_TARGET) == 3
    assert relocation['jump_targets'] == 602
    parameter_source = (work / 'resources/PARAM.PAK').read_bytes()
    parameter_directory = pak(parameter_source)
    voice_index = parameter_directory['names'].index('_voice_param')
    voice_start, voice_size = parameter_directory['entries'][voice_index]
    voice_source = parameter_source[voice_start:voice_start + voice_size]
    voice_count = struct.unpack_from('<I', voice_source)[0]
    cursor = 8
    source_names = []
    for _ in range(voice_count):
        end = voice_source.index(0, cursor)
        source_names.append(voice_source[cursor:end].decode('utf-8'))
        cursor = end + 1
    voice_param, voice_sources, voice_tail = rewrite_voice_param(voice_source, source_names)
    parameter = repack(parameter_source, {'_voice_param': voice_param})
    parameter_out = work / 'script_ready/PARAM.PAK'
    parameter_out.write_bytes(parameter)
    script_path.write_bytes(updated_script)
    glyphs_path = work / 'script_ready/required_glyphs.txt'
    glyphs = set(glyphs_path.read_text('utf-8'))
    metadata_chars = set(SETTINGS_TARGET)
    for item in (*translated_varstr.values(), *voice_sources):
        metadata_chars.update(item['translation'])
    metadata_chars.discard('\n')
    glyphs.update(metadata_chars)
    glyphs.discard('\u200b')
    glyphs_path.write_text(''.join(sorted(glyphs)), encoding='utf-8')
    metadata_sources = _ptp_config.value('text_mapping_5ddec8bd1c')
    (work / 'script_ready/metadata_sources.json').write_text(json.dumps(metadata_sources, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    metadata_proof = {'script_source_sha256': hashlib.sha256(script).hexdigest(), 'script_sha256': hashlib.sha256(updated_script).hexdigest(), 'parameter_source_sha256': hashlib.sha256(parameter_source).hexdigest(), 'parameter_sha256': hashlib.sha256(parameter).hexdigest(), 'chapter_and_special_titles': len(translated_varstr), 'translated_settings_rows': len(replacements), 'voice_names': len(voice_sources), 'voice_parameter_tail_offset': voice_tail, 'voice_parameter_tail_sha256_before': hashlib.sha256(voice_source[voice_tail:]).hexdigest(), 'voice_parameter_tail_sha256_after': hashlib.sha256(voice_param[voice_tail + sum((len(item['translation'].encode('utf-8')) - len(item['source'].encode('utf-8')) for item in voice_sources)):]).hexdigest(), 'required_glyphs': len(glyphs), 'relocation': relocation, 'runtime_tested': False}
    (work / 'script_ready/metadata_proof.json').write_text(json.dumps(metadata_proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    script_proof_path = work / 'script_ready/proof.json'
    script_proof = json.loads(script_proof_path.read_text('utf-8'))
    script_proof['script_sha256'] = metadata_proof['script_sha256']
    script_proof['metadata'] = metadata_proof
    script_proof_path.write_text(json.dumps(script_proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Yamiiro metadata verified', metadata_proof, flush=True)
if __name__ == '__main__':
    main()
