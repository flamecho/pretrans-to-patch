"""Admit printable glyph-supported names, including ordinary half-width Latin."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9208fd1311 as _ptp_config
import copy
import sys
from nameentry_unicode_fix import lua_literal, patch_nameentry as old_transform, repertoires
from patch_codecs import decode, lua_write, parse, walk
from project_io import WORK

def compile_helper():
    sys.path.insert(0, _ptp_config.value('input_c84165d5d6'))
    from lupa.lua52 import LuaRuntime
    supported, _ = repertoires()
    source = '\nlocal Lang\nreturn function(sys, text)\n    if sys:GetLanguage() ~= Lang.Japanese or type(text) ~= "string" or text == "" then\n        return sys:ConvertNotCompatibleCharacter(text)\n    end\n    local supported = __SUPPORTED__\n    local pos, visible = 1, false\n    while pos <= #text do\n        local first, size = string.byte(text, pos), 0\n        if first < 128 then size = 1\n        elseif first >= 194 and first <= 223 then size = 2\n        elseif first >= 224 and first <= 239 then size = 3\n        elseif first >= 240 and first <= 244 then size = 4 end\n        if size == 0 or pos + size - 1 > #text then\n            return sys:ConvertNotCompatibleCharacter(text)\n        end\n        local ch = string.sub(text, pos, pos + size - 1)\n        if ch == "#" or not string.find(supported, ch, 1, true) then\n            return sys:ConvertNotCompatibleCharacter(text)\n        end\n        if ch ~= " " and ch ~= "\u3000" then visible = true end\n        pos = pos + size\n    end\n    if visible then return false end\n    return sys:ConvertNotCompatibleCharacter(text)\nend\n'.replace('__SUPPORTED__', lua_literal(supported))
    runtime = LuaRuntime(encoding=None)
    proto = parse(runtime.eval(b'string.dump')(runtime.execute(source.encode('utf-8'))))
    proto['source'] = '@chs_nameentry_font_policy_v014'
    assert set(proto['upnames']) == {'_ENV', 'Lang'}
    proto['upvalues'] = [(0, 1 if name == 'Lang' else 9) for name in proto['upnames']]
    return (proto, source)

def patch_nameentry(original):
    template, _ = old_transform(original)
    parsed = parse(template[20:])
    helper, source = compile_helper()
    parsed['protos'][4]['protos'] = [helper]
    result = lua_write(original, parsed)
    verify_structure(original, result)
    return (result, source)

def verify_structure(original, patched):
    before, after = (parse(original[20:]), parse(patched[20:]))
    assert original[:38] == patched[:38]
    left, right = (before['protos'][4], after['protos'][4])
    assert len(right['code']) == len(left['code']) + 1
    assert decode(right['code'][35])[:3] == ('MOVE', 5, 4)
    assert decode(right['code'][36])[:2] == ('CLOSURE', 4) and decode(right['code'][36])[4] == 0
    move = lambda pc: pc + (pc > 35)
    for pc, instruction in enumerate(left['code']):
        if pc == 35:
            continue
        actual = right['code'][move(pc)]
        op, a, _, _, bx = decode(instruction)
        if op in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
            n_op, n_a, _, _, n_bx = decode(actual)
            assert (op, a) == (n_op, n_a)
            assert move(pc) + 1 + n_bx - 131071 == move(pc + 1 + bx - 131071)
        else:
            assert actual == instruction
    assert right['upvalues'] == left['upvalues'] + [(0, 0)]
    assert right['upnames'] == left['upnames'] + ['_ENV']
    assert right['locals'] == [(name, move(a), move(b)) for name, a, b in left['locals']]
    assert right['lines'] == left['lines'][:35] + [left['lines'][35]] * 2 + left['lines'][36:]
    assert len(right['protos']) == 1
    helper = right['protos'][0]
    assert helper['source'] == '@chs_nameentry_font_policy_v014' and (not helper['protos']) and (helper['params'] == 2)
    assert set(helper['upnames']) == {'_ENV', 'Lang'}
    assert helper['upvalues'] == [(0, 1 if name == 'Lang' else 9) for name in helper['upnames']]
    supported, added = repertoires()
    assert supported in helper['consts'] and added not in helper['consts']
    allowed = {'code', 'upvalues', 'upnames', 'locals', 'lines', 'protos'}
    assert {k: v for k, v in left.items() if k not in allowed} == {k: v for k, v in right.items() if k not in allowed}
    restored = copy.deepcopy(after)
    restored['protos'][4] = copy.deepcopy(left)
    assert restored == before
    return len(list(walk(after)))
