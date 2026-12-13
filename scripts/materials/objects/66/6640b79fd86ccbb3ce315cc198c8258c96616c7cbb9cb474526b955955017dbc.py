"""Translate OpenStory's display prefix without altering native character lookup keys."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
import copy
import json
import struct
from intake import ROOT, REPORT, save, progress
from _lib import bezel_voltage as B
from _lib import lua52
from build_text_revision import repack_scene, BASE
ROLE_NAMES = _ptp_config.value('role_names_10e76208d5')
STATIC_WRAPS = _ptp_config.value('static_wraps_52dab2618a')

def string(value):
    if value is None:
        return bytes(8)
    raw = value.encode('utf-8') + b'\x00'
    return struct.pack('<Q', len(raw)) + raw

def serialize(p):
    out = bytearray(struct.pack('<IIBBB', p['line'], p['lastline'], p['params'], p['vararg'], p['stack']))
    out += struct.pack('<I', len(p['code'])) + struct.pack('<%dI' % len(p['code']), *p['code'])
    out += struct.pack('<I', len(p['consts']))
    for value in p['consts']:
        if value is None:
            out += b'\x00'
        elif isinstance(value, bool):
            out += bytes((1, value))
        elif isinstance(value, (float, int)):
            out += b'\x03' + struct.pack('<d', value)
        else:
            out += b'\x04' + string(value)
    out += struct.pack('<I', len(p['protos']))
    for child in p['protos']:
        out += serialize(child)
    out += struct.pack('<I', len(p['upvalues']))
    for pair in p['upvalues']:
        out += bytes(pair)
    out += string(p['source'])
    out += struct.pack('<I', len(p['lines'])) + struct.pack('<%dI' % len(p['lines']), *p['lines'])
    out += struct.pack('<I', len(p['locals']))
    for name, start, end in p['locals']:
        out += string(name) + struct.pack('<II', start, end)
    out += struct.pack('<I', len(p['upnames']))
    for name in p['upnames']:
        out += string(name)
    return bytes(out)

def abc(op, a, b, c):
    return lua52.OPNAMES.index(op) | a << 6 | c << 14 | b << 23

def abx(op, a, bx):
    return lua52.OPNAMES.index(op) | a << 6 | bx << 14

def inject_display_hook(raw):
    p = lua52.parse(raw[20:])
    header = raw[20:38]
    assert header + serialize(p) == raw[20:], 'Lua serializer must roundtrip source exactly'
    before = copy.deepcopy(p)
    insertion = 326
    assert lua52.decode(p['code'][325])[:4] == ('MOVE', 45, 46, 0)
    assert lua52.decode(p['code'][326])[:4] == ('SELF', 46, 13, 365)
    constants = p['consts']

    def k(value):
        if value not in constants:
            constants.append(value)
        return constants.index(value)
    body = []
    for source, target in ROLE_NAMES.items():
        body.extend([abc('GETTABUP', 81, 0, 256 + k('string')), abc('GETTABLE', 81, 81, 256 + k('gsub')), abc('MOVE', 82, 45, 0), abx('LOADK', 83, k('^' + source)), abx('LOADK', 84, k(target)), abc('CALL', 81, 4, 2), abc('MOVE', 45, 81, 0)])
    hook = [abc('GETTABLE', 80, 8, 256 + k('OpenStory')), abc('EQ', 0, 42, 80), abx('JMP', 0, 131071 + len(body))] + body
    count = len(hook)
    p['stack'] = max(p['stack'], 85)
    assert len(constants) <= 256
    new_code = []
    for pc, word in enumerate(before['code']):
        if pc == insertion:
            new_code.extend(hook)
        op, a, b, c, bx = lua52.decode(word)
        if op in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
            target = pc + 1 + bx - 131071
            new_pc = pc + (count if pc >= insertion else 0)
            new_target = target + (count if target > insertion else 0)
            word = abx(op, a, new_target - new_pc - 1 + 131071)
        new_code.append(word)
    p['code'] = new_code
    if p['lines']:
        p['lines'][insertion:insertion] = [p['lines'][insertion]] * count
    p['locals'] = [(name, start + (count if start > insertion else 0), end + (count if end >= insertion else 0)) for name, start, end in p['locals']]
    result = raw[:20] + header + serialize(p)
    readback = lua52.parse(result[20:])
    assert readback == p
    for pc, oldword in enumerate(before['code']):
        newpc = pc + (count if pc >= insertion else 0)
        newword = p['code'][newpc]
        op, a, b, c, bx = lua52.decode(oldword)
        if op in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
            target = newpc + 1 + lua52.decode(newword)[4] - 131071
            target -= count if target >= insertion + count else 0
            assert target == pc + 1 + bx - 131071
        else:
            assert oldword == newword
    tests = []
    for dialog_type in (12, 99):
        for source, target in ROLE_NAMES.items():
            text = source + '本篇 \n故事列表已解锁「特典」。'
            regs = {8: {'OpenStory': 12}, 42: dialog_type, 45: text}
            pc, steps = (0, 0)
            environment = {'string': {'gsub': lambda text, pattern, target: target + text[len(pattern) - 1:] if text.startswith(pattern[1:]) else text}}
            while pc < len(hook):
                steps += 1
                assert steps < 100
                op, a, b, c, bx = lua52.decode(hook[pc])
                rk = lambda n: constants[n - 256] if n >= 256 else regs[n]
                if op == 'GETTABLE':
                    regs[a] = regs[b][rk(c)]
                elif op == 'GETTABUP':
                    regs[a] = environment[rk(c)]
                elif op == 'MOVE':
                    regs[a] = regs[b]
                elif op == 'LOADK':
                    regs[a] = constants[bx]
                elif op == 'EQ':
                    pc += int((rk(b) == rk(c)) != bool(a))
                elif op == 'JMP':
                    pc += bx - 131071
                elif op == 'CALL':
                    regs[a] = regs[a](regs[a + 1], regs[a + 2], regs[a + 3])
                else:
                    raise AssertionError(op)
                pc += 1
            expected = target + text[len(source):] if dialog_type == 12 else text
            assert regs[45] == expected
            tests.append({'type': 'OpenStory' if dialog_type == 12 else 'other_dialog_preserved', 'source': source, 'status': 'PASS'})
    return (result, {'insertion_pc': insertion, 'added_instructions': count, 'old_instruction_and_branch_identity': True, 'isolated_added_bytecode_tests': tests, 'native_reverse_name_lookup_unchanged': True, 'game_runtime_tested': False})

def main():
    output = ROOT / 'dynamic_prompt_revision_v1'
    assert not output.exists()
    lua = (ROOT / 'text_revision_v1/lua.nxonnx32.bea').read_bytes()
    member, = [m for m in B.members(lua) if m[0] == 'lua/dialog.lua']
    patched, evidence = inject_display_hook(B.unpack(lua, member))
    loc = (BASE / 'static~localize.bin.nxonnx32.bea').read_bytes()
    lm, = B.members(loc)
    raw = B.unpack(loc, lm)
    strings = B.bin_strings(raw)
    stride = (len(strings) - 1) // 3
    table, pool = struct.unpack_from('<II', raw, 20)
    updated = bytearray(raw[:pool])
    ledger = []
    for i, text in enumerate(strings):
        new_text = text
        if stride + 1 <= i <= stride * 2 and strings[i - stride] in STATIC_WRAPS:
            new_text = STATIC_WRAPS[strings[i - stride]]
            assert new_text.replace('\n', '') == text
            ledger.append({'key': strings[i - stride], 'index': i, 'frozen': text, 'wrapped': new_text})
        struct.pack_into('<I', updated, table + i * 4, len(updated) - pool)
        updated.extend(new_text.encode('utf-8') + b'\x00')
    assert len(B.bin_strings(updated)) == len(strings)
    output.mkdir()
    (output / 'lua.nxonnx32.bea').write_bytes(repack_scene(lua, {member[0]: patched}))
    (output / 'static~localize.bin.nxonnx32.bea').write_bytes(repack_scene(loc, {lm[0]: bytes(updated)}))
    save(output / 'static_dialog_wraps.json', ledger)
    save(REPORT / '动态角色名显示补译核验.json', {'native_table_relocation': 'R_AARCH64_RELATIVE records at 0x7f0630..0x7f06b8 -> Japanese role table at0xa15070', 'forward_lookup': '0x8440', 'reverse_lookup': '0x8280', 'native_display_path': '0x47b0 forward-name ->0x69a10 ParamString0 ->dialog.lua ReplaceString -> SetTextPanel', 'role_display_translations': ROLE_NAMES, 'hook_scope': 'OpenStory dialog only; anchored beginning-of-string replacement after native parameter expansion', **evidence, 'static_dialog_soft_wrap_fields': len(ledger)})
    progress(_ptp_config.value('text_data_704930bbc1'))
    print(json.dumps({'output': str(output), 'role_names': len(ROLE_NAMES), 'static_dialog_wrap_fields': len(ledger), 'added_bytecode': evidence['added_instructions'], 'isolated_tests': len(evidence['isolated_added_bytecode_tests'])}, ensure_ascii=False))
if __name__ == '__main__':
    main()
