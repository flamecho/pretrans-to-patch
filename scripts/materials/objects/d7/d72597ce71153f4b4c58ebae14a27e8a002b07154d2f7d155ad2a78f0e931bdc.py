"""Narrow Lua-side admission of added Han glyphs; retain other native checks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_f19fb60a64 as _ptp_config
import copy
import json
import sys
from patch_codecs import decode, ins, lua_write, parse, walk
from native_font import NativeFont
from project_io import WORK, save_json, sha

def repertoires():
    original = NativeFont((WORK / 'original/effective/members/font.nxonnx32.jaJP.bea/font/main.bffnt').read_bytes())
    final = NativeFont((WORK / 'build/font/main.bffnt').read_bytes())
    supported = ''.join(sorted((c for c in final.cmap if c.isprintable())))
    added = ''.join(sorted((c for c in final.cmap.keys() - original.cmap.keys() if 13312 <= ord(c) <= 40959 or 63744 <= ord(c) <= 64255)))
    assert len(added) == 1281 and set(added) <= set(supported)
    return (supported, added)

def lua_literal(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"').replace('\r', '\\r').replace('\n', '\\n') + '"'

def compile_helper():
    sys.path.insert(0, _ptp_config.value('input_f6c0ee1d03'))
    from lupa.lua52 import LuaRuntime
    supported, added = repertoires()
    source = '\nlocal Lang\nreturn function(sys, text)\n    if sys:GetLanguage() ~= Lang.Japanese then\n        return sys:ConvertNotCompatibleCharacter(text)\n    end\n    if type(text) ~= "string" or text == "" then\n        return sys:ConvertNotCompatibleCharacter(text)\n    end\n    local supported = __SUPPORTED__\n    local added = __ADDED__\n    local count, contains_added, pos = 0, false, 1\n    while pos <= #text do\n        local first = string.byte(text, pos)\n        local size = 0\n        if first < 128 then size = 1\n        elseif first >= 194 and first <= 223 then size = 2\n        elseif first >= 224 and first <= 239 then size = 3\n        elseif first >= 240 and first <= 244 then size = 4 end\n        if size == 0 or pos + size - 1 > #text then\n            return sys:ConvertNotCompatibleCharacter(text)\n        end\n        local ch = string.sub(text, pos, pos + size - 1)\n        if not string.find(supported, ch, 1, true) then\n            return sys:ConvertNotCompatibleCharacter(text)\n        end\n        if string.find(added, ch, 1, true) then\n            contains_added = true\n        elseif sys:ConvertNotCompatibleCharacter(ch) then\n            return sys:ConvertNotCompatibleCharacter(text)\n        end\n        count = count + #ch\n        pos = pos + size\n    end\n    if count == #text and contains_added then\n        return false\n    end\n    return sys:ConvertNotCompatibleCharacter(text)\nend\n'.replace('__SUPPORTED__', lua_literal(supported)).replace('__ADDED__', lua_literal(added))
    runtime = LuaRuntime(encoding=None)
    helper = runtime.execute(source.encode('utf-8'))
    chunk = runtime.eval(b'string.dump')(helper)
    prototype = parse(chunk)
    prototype['source'] = '@chs_nameentry_unicode'
    assert prototype['params'] == 2 and set(prototype['upnames']) == {'Lang', '_ENV'}
    assert not prototype['protos']
    return (prototype, source)

def patch_nameentry(raw):
    p = parse(raw[20:])
    target = dict(walk(p))['main.4']
    assert not target['protos'] and len(target['upvalues']) == 9
    assert target['upnames'][1] == 'Lang' and p['upnames'] == ['_ENV']
    old = list(target['code'])
    assert decode(old[34])[:3] == ('GETUPVAL', 4, 0)
    op, register, source, key, _ = decode(old[35])
    assert (op, register, source) == ('SELF', 4, 4)
    assert target['consts'][key - 256] == 'ConvertNotCompatibleCharacter'
    helper, source_text = compile_helper()
    env_index = len(target['upvalues'])
    target['upvalues'].append((0, 0))
    target['upnames'].append('_ENV')
    helper['upvalues'] = [(0, 1 if name == 'Lang' else env_index) for name in helper['upnames']]
    target['protos'].append(helper)

    def relocate(pc):
        return pc + (1 if pc > 35 else 0)
    for pc, word in enumerate(old):
        op, a, _, _, bx = decode(word)
        if op in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
            destination = pc + 1 + bx - 131071
            old[pc] = ins(op, a, bx=relocate(destination) - relocate(pc) - 1 + 131071)
    target['code'] = old[:35] + [ins('MOVE', 5, 4), ins('CLOSURE', 4, bx=0)] + old[36:]
    if target['lines']:
        target['lines'] = target['lines'][:35] + [target['lines'][35]] * 2 + target['lines'][36:]
    target['locals'] = [(name, relocate(a), relocate(b)) for name, a, b in target['locals']]
    output = lua_write(raw, p)
    return (output, source_text)

def verify_structure(original, patched):
    assert original[:38] == patched[:38]
    before, after = (parse(original[20:]), parse(patched[20:]))
    old_target = dict(walk(before))['main.4']
    new_target = dict(walk(after))['main.4']
    assert len(new_target['code']) == len(old_target['code']) + 1
    assert decode(new_target['code'][35])[:3] == ('MOVE', 5, 4)
    assert decode(new_target['code'][36])[:2] == ('CLOSURE', 4)
    assert decode(new_target['code'][36])[4] == 0
    move_pc = lambda pc: pc + (1 if pc > 35 else 0)
    for pc, word in enumerate(old_target['code']):
        if pc == 35:
            continue
        actual = new_target['code'][move_pc(pc)]
        op, a, _, _, bx = decode(word)
        if op in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
            nop, na, _, _, nbx = decode(actual)
            assert (op, a) == (nop, na)
            assert move_pc(pc) + 1 + nbx - 131071 == move_pc(pc + 1 + bx - 131071)
        else:
            assert actual == word
    assert new_target['upvalues'] == old_target['upvalues'] + [(0, 0)]
    assert new_target['upnames'] == old_target['upnames'] + ['_ENV']
    assert len(new_target['protos']) == 1
    helper = new_target['protos'][0]
    assert helper['params'] == 2 and (not helper['protos'])
    assert set(helper['upnames']) == {'Lang', '_ENV'}
    assert helper['upvalues'] == [(0, 1 if name == 'Lang' else 9) for name in helper['upnames']]
    supported, added = repertoires()
    assert supported in helper['consts'] and added in helper['consts']
    assert new_target['locals'] == [(name, move_pc(a), move_pc(b)) for name, a, b in old_target['locals']]
    assert new_target['lines'] == old_target['lines'][:35] + [old_target['lines'][35]] * 2 + old_target['lines'][36:]
    allowed = {'code', 'upvalues', 'upnames', 'protos', 'locals', 'lines'}
    assert {k: v for k, v in new_target.items() if k not in allowed} == {k: v for k, v in old_target.items() if k not in allowed}
    restored = copy.deepcopy(after)
    restored['protos'][4] = copy.deepcopy(old_target)
    assert restored == before
    return len(list(walk(after)))
