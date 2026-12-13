"""Check this release's name-entry callback with bounded, explicit service stubs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import copy
import hashlib
import json
import zipfile
from intake import ROOT, REPORT, progress
from _lib import bezel_voltage as B
from _lib import lua52
from supplement_dynamic_prompts import serialize
from native_font_sample import NativeFont
from audit_native_font import decode_sheets

def main():
    state = json.loads((REPORT / '当前阶段.json').read_text(encoding='utf-8'))
    incident = Path(state['name_entry_issue_report'])
    output = incident / '成品姓名输入分支与字形核验.json'
    assert not output.exists(), 'Preserve an existing verification result'
    release = {'archive': json.loads((REPORT / '成品待核验.json').read_text(encoding='utf-8'))}
    archive_path = Path(release['archive']['path'])
    assert hashlib.sha256(archive_path.read_bytes()).hexdigest() == release['archive']['sha256']
    prefix = 'atmosphere/contents/01008AF00EA12000/romfs/Archive/'
    with zipfile.ZipFile(archive_path) as archive:
        lua_package = archive.read(prefix + 'lua.nxonnx32.bea')
        font_package = archive.read(prefix + 'font.nxonnx32.jaJP.bea')
        localize_package = archive.read(prefix + 'static~localize.bin.nxonnx32.bea')
    member, = [m for m in B.members(lua_package) if m[0] == 'lua/nameentry.lua']
    raw = B.unpack(lua_package, member)
    root = lua52.parse(raw[20:])
    callback = root['protos'][4]
    assert callback['upvalues'] == [(1, 2), (1, 13), (1, 39), (1, 40), (1, 44), (1, 46), (1, 10), (1, 14), (1, 49)]
    original_package = (ROOT / 'original_romfs/Archive/lua.nxonnx32.bea').read_bytes()
    original_member, = [m for m in B.members(original_package) if m[0] == 'lua/nameentry.lua']
    original_raw = B.unpack(original_package, original_member)
    original_root = lua52.parse(original_raw[20:])
    assert callback['code'][34] == 2147680279
    assert original_root['protos'][4]['code'][34] == 261
    inverted = copy.deepcopy(root)
    inverted['protos'][4]['code'][34] = original_root['protos'][4]['code'][34]
    assert inverted == original_root
    assert original_raw[:38] + serialize(inverted) == original_raw
    assert original_raw[:38] + serialize(root) == raw
    lm, = B.members(localize_package)
    localize = B.bin_strings(B.unpack(localize_package, lm))
    stride = (len(localize) - 1) // 3
    localized = [{localize[i]: localize[i + stride * (language + 1)] for i in range(1, stride + 1)} for language in (0, 1)]

    def run_case(slot, language, previous, response, reserved=False):
        calls = []
        names = {0: '立花', 1: '夏美'}
        names[slot] = previous
        surname_slot = 0 if language == 0 else 1
        guide_key = 'NAMEENTRY_LASTNAME_ENTRY' if slot == surname_slot else 'NAMEENTRY_FIRSTNAME_ENTRY'

        def keyboard(self, guide, current):
            assert current == previous, (slot, language, current, previous)
            assert guide == localized[language][guide_key], (slot, language, guide, guide_key)
            calls.append(('ShowKeyboard', response))
            return response

        def forbidden_conversion(self, text):
            raise AssertionError('Legacy name conversion must be unreachable')

        def character_id(self, text):
            calls.append(('GetCharacterNameId', text))
            return 1 if reserved else 0

        def dialog(kind):
            calls.append(('Dialog', kind))
            return 0

        def forbidden_parameter_read(self, index):
            raise AssertionError('Filtered-name parameter read must be unreachable')
        system = {'GetLanguage': lambda self: language, 'GetLocalizeText': lambda self, key: localized[language][key], 'ShowKeyboard': keyboard, 'ConvertNotCompatibleCharacter': forbidden_conversion, 'GetCharacterNameId': character_id, 'GetParamString': forbidden_parameter_read}
        updated_ui = []
        upvalues = [system, {'Japanese': 0}, 0, 1, names, dialog, {'NameWrongChara': 12, 'WrongName': 13}, {'None': 0}, lambda selected: updated_ui.append(selected)]
        regs = {0: slot}
        pc = 0
        visited = []

        def truth(value):
            return value is not None and value is not False

        def rk(value):
            return callback['consts'][value - 256] if value >= 256 else regs[value]
        for _ in range(150):
            visited.append(pc)
            op, a, b, c, bx = lua52.decode(callback['code'][pc])
            if op == 'LOADK':
                regs[a] = callback['consts'][bx]
            elif op == 'GETUPVAL':
                regs[a] = upvalues[b]
            elif op == 'MOVE':
                regs[a] = regs[b]
            elif op == 'GETTABUP':
                regs[a] = upvalues[b][rk(c)]
            elif op == 'SETTABUP':
                upvalues[a][rk(b)] = rk(c)
            elif op == 'SELF':
                obj = regs[b]
                method = obj[rk(c)]
                regs[a + 1], regs[a] = (obj, method)
            elif op == 'EQ':
                pc += int((rk(b) == rk(c)) != bool(a))
            elif op == 'TEST':
                pc += int(truth(regs[a]) != bool(c))
            elif op == 'TESTSET':
                if truth(regs[b]) == bool(c):
                    regs[a] = regs[b]
                else:
                    pc += 1
            elif op == 'JMP':
                pc += bx - 131071
            elif op == 'CALL':
                assert b > 0 and c > 0
                result = regs[a](*[regs[i] for i in range(a + 1, a + b)])
                if c == 2:
                    regs[a] = result
                else:
                    assert c == 1
            elif op == 'RETURN':
                break
            else:
                raise AssertionError(('Unmodeled instruction', pc, op))
            pc += 1
        else:
            raise AssertionError('Instruction limit exceeded')
        assert not any((35 <= position <= 47 for position in visited))
        assert ('Dialog', 12) not in calls
        expected = previous if response == '' else response
        if reserved:
            expected = '？？？' if language == 0 else '???'
            assert ('Dialog', 13) in calls
        assert names[slot] == expected
        assert updated_ui == [slot]
        return {'slot': slot, 'language': language, 'previous': previous, 'input': response, 'reserved_name_case': reserved, 'result': names[slot], 'legacy_conversion_called': False, 'unsupported_character_dialog_called': False, 'native_character_identity_check_retained': True, 'visited_pcs': visited, 'status': 'PASS'}
    samples = ['王', '张', '李', '陈', '刘', '赵', '周', '吴', '林', '晓梦', '诗涵', '若曦', '雨桐', '小兰', '夏美', '欧阳', '慕容', '刘慕容司徒', 'Alice', 'S']
    tests = []
    for slot in (0, 1):
        for language in (0, 1):
            for name in samples:
                tests.append(run_case(slot, language, '立花' if slot == 0 else '夏美', name))
            tests.append(run_case(slot, language, '晓梦', ''))
            tests.append(run_case(slot, language, '晓梦', 'デューイ', True))
    assert len(tests) == 88
    fm, = B.members(font_package)
    font = NativeFont(B.unpack(font_package, fm))
    sheets = decode_sheets(font)
    glyphs = []
    for char in sorted(set(''.join(samples))):
        assert ord(char) in font.font.char_map, ('Sample character not mapped', char)
        index = font.font.char_map[ord(char)]
        _, sheet, x, y = font.box(char)
        mask = sheets[sheet].crop((x, y, x + 55, y + 62))
        assert mask.getbbox() is not None, ('Sample character blank', char)
        glyphs.append({'character': char, 'native_mapping_index': index, 'bitmap_nonblank': True})
    result = {'status': 'PASS', 'release_sha256': release['archive']['sha256'], 'original_vs_patch_difference': 'Only nameentry.lua child prototype 4, instruction 34: GETUPVAL -> JMP to PC48', 'legacy_conversion_and_warning_block_unreachable': True, 'surname_and_given_name_same_callback': True, 'case_count': len(tests), 'sample_names': samples, 'native_glyph_characters_checked': len(glyphs), 'keyboard_guides': {key: localized[0][key] for key in ('NAMEENTRY_LASTNAME_ENTRY', 'NAMEENTRY_FIRSTNAME_ENTRY')}, 'tests': tests, 'native_glyphs': glyphs, 'reference_model_note': 'The initial test assumed a fixed surname slot across languages; original callback inspection established the intentional JP/EN slot reversal. No patch bytes changed for that test correction.', 'test_limitations': 'Actual packaged Lua instructions modeled in isolation. Native keyboard, role query, GUI and dialogs are explicit stubs. No game or hardware was run.', 'runtime_tested': False}
    with output.open('x', encoding='utf-8') as handle:
        handle.write(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    progress(f'成品取名回调88项隔离核验通过：中文/拉丁输入、取消和原角色保留名分支均检查，{len(glyphs)}种样例字形经实际字库回读非空。日英姓名槽次序沿用原版，旧日文字表转换/提示区不可达；无需新增补丁字节，准备恢复此前停用的汉化。')
    print(json.dumps({'status': 'PASS', 'cases': len(tests), 'sample_glyphs': len(glyphs), 'no_new_patch_bytes_needed': True, 'report': str(output), 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
