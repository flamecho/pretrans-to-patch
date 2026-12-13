"""Run actual patched Lua 5.2 with explicitly modeled game services."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_55908fe685 as _ptp_config
import argparse
import json
import sys
import zipfile
from pathlib import Path
from nameentry_unicode_fix import repertoires, verify_structure
from patch_codecs import lua_proto, members, parse, unpack
from native_font import NativeFont
from project_io import REPORT, WORK, progress, save_json
sys.path.insert(0, str(WORK / 'intake/python_deps'))
from lupa.lua52 import LuaRuntime

def test_actual_lua(original, patched):
    assert verify_structure(original, patched) == 8
    old, new = (parse(original[20:])['protos'][4], parse(patched[20:])['protos'][4])
    runtime = LuaRuntime(encoding=None, unpack_returned_tuples=True)
    load = runtime.eval(b'function(s) return assert(load(s, "@nameentry_fixture", "b")) end')
    setup = runtime.eval(b'debug.setupvalue')
    globals_ = runtime.globals()
    original_chars = NativeFont((WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt').read_bytes()).cmap

    def legacy_model(value):
        try:
            text = value.decode('utf-8')
        except UnicodeDecodeError:
            return (True, b'?')
        converted = ''.join((c if c in original_chars and c not in '#\r\n\x00' else '?' for c in text))
        return (converted != text, converted.encode('utf-8'))
    make_services = runtime.eval(_ptp_config.bytes_value('binary_data_d11c6cfc17'))

    def run(prototype, value, language=0, field=0, role=0):
        services = make_services(language, value, role, legacy_model)
        fn = load(patched[20:38] + lua_proto(prototype))
        upvalues = {'Sys': services[b'sys'], 'Lang': services[b'lang'], 'sel_name1': 0, 'sel_name2': 1, 'name': services[b'names'], 'dialog': services[b'dialog'], 'DlgType': services[b'types'], 'Chara': services[b'chara'], 'update_select': services[b'select'], '_ENV': globals_}
        for index, name in enumerate(prototype['upnames'], 1):
            setup(fn, index, upvalues[name])
        fn(field)
        return {'names': [services[b'names'][i] for i in (0, 1)], 'dialogs': list(services[b'dialogs'].values()), 'selected': list(services[b'selected'].values())}
    supported, added = repertoires()
    service = make_services(0, b'', 0, legacy_model)
    helper_proto = new['protos'][0]
    helper = load(patched[20:38] + lua_proto(helper_proto))
    for index, name in enumerate(helper_proto['upnames'], 1):
        setup(helper, index, service[b'lang'] if name == 'Lang' else globals_)
    for c in added:
        assert helper(service[b'sys'], c.encode('utf-8')) is False, c
    cases = ['张三', '陈晓', '简体中文名', '张A', '张#', '立花', '夏美', '', '𰻞', '张\n', '张\x00']
    rows = []
    for language in (0, 1):
        for field in (0, 1):
            for text in cases:
                value = text.encode('utf-8')
                before, after = (run(old, value, language, field), run(new, value, language, field))
                expected_admitted = language == 0 and bool(set(text) & set(added)) and all((c in supported and (c in added or not legacy_model(c.encode('utf-8'))[0]) for c in text))
                if expected_admitted:
                    assert after['names'][field] == value and b'NameWrongChara' not in after['dialogs']
                    assert before['names'][field] != value and b'NameWrongChara' in before['dialogs']
                else:
                    assert after == before, (text, language, field, before, after)
                assert after['selected'] == [field]
                rows.append({'input': text, 'language': language, 'field': field, 'added_han_admitted': expected_admitted, 'passed': True})
    for field in (0, 1):
        value = '张三'.encode('utf-8')
        result = run(new, value, 0, field, role=3)
        assert b'WrongName' in result['dialogs'] and result['names'][field] == '？？？'.encode('utf-8')
    for value in (b'\x80\xe5\xbc\xa0', b'\xc0\x80'):
        assert run(new, value) == run(old, value)
    return {'actual_lua_runtime': 'Lua 5.2', 'added_han_glyphs_exhaustively_checked': len(added), 'full_nameentry_flow_cases': len(rows), 'role_name_rejection_preserved': True, 'keyboard_cancel_preserved': True, 'malformed_utf8_falls_back': True, 'english_and_non_added_character_policies_retained': True, 'cases': rows, 'services': 'explicit modeled original-font repertoire/keyboard/dialog services; no game or native validator executed', 'runtime_tested': False}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--zip', type=Path)
    args = parser.parse_args()
    if args.zip:
        with zipfile.ZipFile(args.zip) as archive:
            data = archive.read('atmosphere/contents/010068300E08E000/romfs/Archive/lua.nxonnx32.bea')
    else:
        data = (WORK / 'build/nameentry_v013/stage/atmosphere/contents/010068300E08E000/romfs/Archive/lua.nxonnx32.bea').read_bytes()
    member = {m[0]: m for m in members(data)}['lua/nameentry.lua']
    patched = unpack(data, member)
    original = (WORK / 'original/effective/members/lua.nxonnx32.bea/lua/nameentry.lua').read_bytes()
    result = test_actual_lua(original, patched)
    result.update(passed=True, from_zip=str(args.zip) if args.zip else None)
    name = 'release_behavior_checks.json' if args.zip else 'stage_behavior_checks.json'
    save_json(WORK / 'analysis/nameentry_v013' / name, result)
    save_json(REPORT / ('姓名输入_v0.1.3_' + name), result)
    progress(f"姓名输入实际Lua5.2隔离检查通过：1175个新增汉字逐项测试，{result['full_nameentry_flow_cases']}组姓/名/语言/取消/不支持字符流程通过，角色重名与非法UTF8分支保留；游戏服务为明确标注的测试替身，非游戏运行实测。")
    print(json.dumps({k: v for k, v in result.items() if k != 'cases'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
