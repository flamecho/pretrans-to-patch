"""Real Lua 5.2 name flow backed by actual native conversion/whitelist code."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
import json
import string
import sys
import zipfile
from pathlib import Path
from nameentry_font_policy_v014 import verify_structure
from nameentry_unicode_fix import repertoires
from native_name_converter import NativeNameConverter
from patch_codecs import lua_proto, members, parse, unpack
from project_io import REPORT, WORK, progress, save_json
sys.path.insert(0, _ptp_config.value('input_de3f4682e1'))
from lupa.lua52 import LuaRuntime

def test_actual_lua(original, previous, patched):
    assert verify_structure(original, patched) == 8
    prototypes = {'retail': parse(original[20:])['protos'][4], 'v013': parse(previous[20:])['protos'][4], 'v014': parse(patched[20:])['protos'][4]}
    runtime = LuaRuntime(encoding=None, unpack_returned_tuples=True)
    loader = runtime.eval(b'function(raw) return assert(load(raw, "@native_backed_name_fixture", "b")) end')
    setup = runtime.eval(b'debug.setupvalue')
    native = NativeNameConverter()
    make_services = runtime.eval(_ptp_config.bytes_value('binary_data_636dae4342'))
    fixture_lifetime_roots = []

    def run(version, text, language=1, field=0, role=0):
        services = make_services(language, text, role, lambda value: native.convert(value, language))
        assert services[b'names'][0].decode('utf-8') == '立花'
        assert services[b'names'][1].decode('utf-8') == '夏美'
        prototype = prototypes[version]
        function = loader(patched[20:38] + lua_proto(prototype))
        values = {'Sys': services[b'sys'], 'Lang': services[b'lang'], 'sel_name1': 0, 'sel_name2': 1, 'name': services[b'names'], 'dialog': services[b'dialog'], 'DlgType': services[b'types'], 'Chara': services[b'chara'], 'update_select': services[b'select'], '_ENV': runtime.globals()}
        for i, name in enumerate(prototype['upnames'], 1):
            setup(function, i, values[name])
        fixture_lifetime_roots.append((services, function, values))
        try:
            function(field)
        except Exception as error:
            raise RuntimeError(f'name fixture failed: version={version}, text={text!r}, language={language}, field={field}, role={role}') from error
        runtime.execute(b'collectgarbage("collect")')
        return {'names': [services[b'names'][i] for i in (0, 1)], 'dialogs': list(services[b'dialogs'].values()), 'selected': list(services[b'selected'].values())}
    alphabet = string.ascii_letters + string.digits
    for character in alphabet:
        assert not native.predicate(character)
        for field in (0, 1):
            value = character.encode()
            old, new = (run('v013', value, field=field), run('v014', value, field=field))
            assert b'NameWrongChara' in old['dialogs']
            assert new['names'][field] == value and (not new['dialogs']) and (new['selected'] == [field])
    samples = ['Alice', 'abc12', 'A1b2C', '张A', 'A张', 'Li An', 'ＡＢＣ', '立花', '夏美', '张三', '陈晓', '王小明', '你好', '简体中文名']
    cases = []
    for field in (0, 1):
        for text in samples:
            value = text.encode('utf-8')
            result = run('v014', value, field=field)
            assert result['names'][field] == value and (not result['dialogs'])
            cases.append({'input': text, 'field': field, 'passed': True})
        for text in ('Alice', 'abc12', '立花', '张三', 'Li An', ''):
            value = text.encode('utf-8')
            assert run('v014', value, 2, field) == run('retail', value, 2, field)
        for text in ('', '𰻞', 'A#', '张\n', '     '):
            value = text.encode('utf-8')
            assert run('v014', value, 1, field) == run('retail', value, 1, field)
        role_result = run('v014', b'Alice', field=field, role=3)
        assert b'WrongName' in role_result['dialogs'] and role_result['names'][field] == '？？？'.encode('utf-8')
    helper_proto = prototypes['v014']['protos'][0]
    helper = loader(patched[20:38] + lua_proto(helper_proto))
    services = make_services(1, b'', 0, lambda value: native.convert(value, 1))
    for i, name in enumerate(helper_proto['upnames'], 1):
        setup(helper, i, services[b'lang'] if name == 'Lang' else runtime.globals())
    supported, added = repertoires()
    for c in added:
        assert helper(services[b'sys'], c.encode('utf-8')) is False
    return {'passed': True, 'lua_runtime': 'Lua 5.2', 'ascii_letter_digit_tests_both_fields': len(alphabet) * 2, 'v013_ascii_failure_reproduced_with_native_converter': True, 'mixed_name_flow_cases': cases, 'added_han_checked': len(added), 'english_mode_matches_original': True, 'cancel_role_empty_unsupported_and_control_checks_preserved': True, 'native_converter': native.evidence(), 'remaining_test_doubles': ['keyboard UI result', 'dialog display', 'role-name query result', 'selection update'], 'fixture_services_retained_for_lua_chunk_lifetime': True, 'lua_full_gc_forced_after_each_name_flow_case': True, 'runtime_tested': False}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--zip', type=Path)
    args = parser.parse_args()
    name = 'atmosphere/contents/0100C2000E08C000/romfs/Archive/lua.nxonnx32.bea'
    if args.zip:
        with zipfile.ZipFile(args.zip) as archive:
            data = archive.read(name)
    else:
        data = (WORK / 'build/stage' / name).read_bytes()
    patched = unpack(data, {m[0]: m for m in members(data)}['lua/nameentry.lua'])
    previous_release = json.loads(Path(_ptp_config.value('input_08ac782d95')).read_text(encoding='utf-8'))
    with zipfile.ZipFile(previous_release['path']) as archive:
        data = archive.read(name.replace('0100C2000E08C000', '010068300E08E000'))
        previous = unpack(data, {m[0]: m for m in members(data)}['lua/nameentry.lua'])
    original = (WORK / 'original/effective/members/lua.nxonnx32.bea/lua/nameentry.lua').read_bytes()
    result = test_actual_lua(original, previous, patched)
    result['from_zip'] = str(args.zip) if args.zip else None
    filename = 'release_behavior_checks.json' if args.zip else 'stage_behavior_checks.json'
    save_json(WORK / 'analysis/nameentry_behavior' / filename, result)
    save_json(REPORT / ('姓名输入_v0.1.4_' + filename), result)
    progress(_ptp_config.value('text_data_85ffe3d4b4'))
    print(json.dumps({k: v for k, v in result.items() if k != 'mixed_name_flow_cases'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
