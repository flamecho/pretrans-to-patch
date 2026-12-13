"""Isolated native CPU checks. No game, audio device, emulator UI or save is run."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import gc
import json
import struct
import zipfile
from build_revision import *
from audit_addressables_crc_v2 import read_u32, read_catalog_string, resolve_type_name
from probe_voice_routing_20261205 import VoiceProbe
from unicorn import UC_HOOK_CODE
from unicorn import arm64_const as reg

def catalog_voices(data):
    keys = read_u32(data, 8)
    size = read_u32(data, keys - 4)
    assert size % 8 == 0
    voices, locations, types, seen, all_audio = (set(), set(), {}, set(), set())
    for pos in range(keys, keys + size, 8):
        key, locarray = struct.unpack_from('<II', data, pos)
        typ, obj = struct.unpack_from('<II', data, key)
        if typ not in types:
            types[typ] = resolve_type_name(data, typ)[1]
        for off in range(locarray, locarray + read_u32(data, locarray - 4), 4):
            loc = read_u32(data, off)
            if loc in seen:
                continue
            seen.add(loc)
            restype = resolve_type_name(data, read_u32(data, loc + 24))[1]
            if restype == 'UnityEngine.AudioClip':
                all_audio.add(loc)
                primary = read_catalog_string(data, read_u32(data, loc), '/')
                if primary.startswith('Naninovel/Voice/'):
                    voices.add(primary.removeprefix('Naninovel/Voice/'))
                    locations.add(loc)
    assert len(voices) == 14895, len(voices)
    assert len(locations) == 14895, len(locations)
    assert len(all_audio) == 15520, len(all_audio)
    return voices

class RepairProbe(image_tools.Probe):

    def __init__(self, raw, source, image, metadata, voices, base):
        super().__init__(raw, source, image, metadata, base)
        self.voices = voices
        tokenword = struct.unpack_from('<I', source, image_tools.LOAD_SITE)[0]
        slot = struct.unpack_from('<Q', source, 116400128 + (tokenword >> 10 & 4095) * 8)[0]
        self.initialize(slot)
        resolved = 0
        for at in range(image_tools.POOL_START, image_tools.GUARD, 8):
            token = struct.unpack_from('<Q', image, at)[0]
            if token:
                assert self.objects[self.qword(at)] == self.text((token & 536870911) >> 1)
                resolved += 1
        assert resolved == 474 and self.load_actual_callsite() in self.objects
        calls = len(self.calls)
        self.initialize(slot)
        assert len(self.calls) == calls
        empty_slot = self.qword(116273792) - base
        self.initialize(empty_slot)
        self.empty = self.qword(empty_slot)
        self.fake_class = self.alloc(bytes(2560))
        self.write32(self.fake_class + 228, 1)
        self.class_slot = self.alloc(struct.pack('<Q', self.fake_class))
        for got in (116274752, 116275744, 116275736, 116275728, 116402536, 116402520, 116402504, 116945032, 116950704):
            self.write64(base + got, self.class_slot)
        prefix_slot = self.qword(116948136) - base
        self.initialize(prefix_slot)
        assert self.string(self.qword(prefix_slot)) == 'Naninovel/Voice/'
        self.write64(base + 116274752, self.class_slot)
        self.mu.mem_write(base + 121276786, b'\x01')
        self.workspace_start = self.heap_offset
        self.pending = False
        self.suspend = False
        self.fallback_calls = []
        self.exist_queries = []
        self.addressable_queries = []
        for at in (69884224, 69895680, 30404576, 5635376, 34746480, 55076192, 57641248, 57641520, 69872384, 69898784, 69898832, 69817088, 34746736, 5636544, 69494464, 69506944):
            self.mu.hook_add(UC_HOOK_CODE, self.stub, begin=base + at, end=base + at)

    def alloc(self, data):
        ptr = self.heap_base + self.heap_offset
        self.heap_offset += len(data) + 15 & ~15
        assert self.heap_offset < 15 * 1024 * 1024
        self.mu.mem_write(ptr, data)
        return ptr

    def new(self, text):
        data = text.encode('utf-16-le')
        return self.alloc(struct.pack('<QQI', self.fake_class, 0, len(data) // 2) + data + b'\x00\x00')

    def string(self, ptr):
        if ptr == 0:
            return None
        n = self.read32(ptr + 16)
        assert n < 100000
        return bytes(self.mu.mem_read(ptr + 20, 2 * n)).decode('utf-16-le')

    def read32(self, ptr):
        return struct.unpack('<I', self.mu.mem_read(ptr, 4))[0]

    def read64(self, ptr):
        return struct.unpack('<Q', self.mu.mem_read(ptr, 8))[0]

    def write32(self, ptr, value):
        self.mu.mem_write(ptr, struct.pack('<I', value))

    def write64(self, ptr, value):
        self.mu.mem_write(ptr, struct.pack('<Q', value))

    def x(self, n, value=None):
        r = getattr(reg, f'UC_ARM64_REG_X{n}')
        if value is not None:
            self.mu.reg_write(r, value)
        return self.mu.reg_read(r)

    def run(self, start, end, count=10000):
        self.mu.emu_start(self.base + start, self.base + end, count=count)
        assert self.mu.reg_read(reg.UC_ARM64_REG_PC) == self.base + end, hex(self.mu.reg_read(reg.UC_ARM64_REG_PC))

    def setup(self):
        self.heap_offset = self.workspace_start
        stack = self.stack_base + 1040384
        self.mu.reg_write(reg.UC_ARM64_REG_SP, stack)
        self.x(29, stack + 128)
        self.fallback_calls = []
        self.exist_queries = []
        self.addressable_queries = []
        return stack

    def stub(self, mu, address, size, user):
        at, result = (address - self.base, None)
        x0, x1, x2 = (self.x(0), self.x(1), self.x(2))
        if at == 69884224:
            s = self.string(x0)
            assert 0 <= x1 <= x1 + x2 <= len(s)
            result = self.new(s[x1:x1 + x2])
        elif at == 69895680:
            result = self.new(self.string(x0)[x1:])
        elif at == 30404576:
            self.fallback_calls.append((x0, x1, x2, self.x(3)))
            result = self.new('原生查询回退')
        elif at == 34746480:
            text = self.string(x0)
            self.exist_queries.append(text)
            self.pending = text.split('.')[0] in self.voices
            result = int(self.pending)
            self.x(1, 0)
        elif at == 55076192:
            pass
        elif at == 57641248:
            result = int(not self.suspend)
        elif at == 57641520:
            result = int(self.pending)
        elif at == 69872384:
            result = int(not self.string(x0))
        elif at == 69898784:
            result = int(chr(x1) in self.string(x0))
        elif at == 69898832:
            result = self.string(x0).find(chr(x1)) & 4294967295
        elif at == 69817088:
            result = self.new((self.string(x0) or '') + (self.string(x1) or ''))
        elif at == 34746736:
            key = self.string(x0)
            self.addressable_queries.append(key)
            result = int(key.startswith('Naninovel/Voice/') and key[16:] in self.voices)
            self.x(1, 0)
        elif at == 5636544:
            result = self.alloc(bytes(256))
        elif at == 69494464:
            array = self.alloc(struct.pack('<4Q', self.fake_class, 0, 0, 4) + bytes(32))
            self.write64(x0 + 16, array)
        elif at == 69506944:
            n = self.read32(x0 + 24)
            array = self.read64(x0 + 16)
            result = self.alloc(struct.pack('<4Q', self.fake_class, 0, 0, n) + bytes(self.mu.mem_read(array + 32, n * 8)))
        elif at == 5635376:
            pass
        else:
            raise AssertionError(hex(at))
        if result is not None:
            self.x(0, result)
        self.mu.reg_write(reg.UC_ARM64_REG_PC, self.x(30))

    def choice(self, text, kind):
        stack = self.setup()
        expected = {n: 5787125521171087360 + n * 16 for n in range(19, 30)}
        for n, value in expected.items():
            self.x(n, value)
        incoming = 0 if text is None else self.new(text)
        self.x(25, incoming)
        self.x(0, self.fake_class)
        self.x(1, incoming)
        self.x(2, self.class_slot)
        self.x(3, 0)
        site = SITES[0] if kind == 'CSelectSet' else SITES[1]
        self.run(site, site + 4)
        display, key = (self.string(self.x(0)), self.string(self.x(25)))
        assert self.mu.reg_read(reg.UC_ARM64_REG_SP) == stack
        for n, value in expected.items():
            if n != 25:
                assert self.x(n) == value, (kind, n)
        array = self.alloc(bytes(144))
        if kind == 'CSelectSet':
            self.x(28, array)
            self.run(35184184, 35184200)
            stored = self.read64(array + 96)
        else:
            self.x(27, array)
            self.run(35179500, 35179516)
            stored = self.read64(array + 80)
        assert self.string(stored) == key
        return (key, display, list(self.fallback_calls))

    def native_exists_key(self, voice):
        self.setup()
        self.x(20, self.new(voice))
        self.run(34791992, 34792100)
        assert len(self.addressable_queries) == 1
        return (self.addressable_queries[0], bool(self.x(0)))

    def log_gate(self, voice, display, suspend=False):
        self.setup()
        self.pending, self.suspend = (False, suspend)
        instance = self.alloc(bytes(256))
        state = self.alloc(bytes(256))
        self.write64(instance + 184, self.new(voice))
        self.write64(state + 40, self.new(display))
        self.write64(state + 48, instance)
        self.x(19, state)
        self.x(24, instance)
        if suspend:
            self.run(35108896, 35109852)
            self.run(35109852, 35109876)
            assert self.read32(state) == 0
            self.suspend = False
            self.run(35108676, 35109056)
            assert self.read32(state) == 4294967295
        else:
            self.run(35108896, 35109056)
        saved = self.string(self.read64(instance + 184))
        outgoing = self.string(self.x(20))
        assert saved == outgoing
        panel = self.alloc(bytes(128))
        self.write64(state + 64, panel)
        self.write32(state + 56, 0)
        self.x(21, self.empty)
        self.x(22, panel)
        self.run(35109456, 35109488)
        assert self.x(0) == panel and self.string(self.x(1)) == display
        assert self.string(self.x(3)) == outgoing
        vtable = self.alloc(bytes(2048))
        self.write64(panel, vtable)
        self.write64(vtable + 1864, self.base + 35109908)
        self.x(22, panel)
        self.x(23, self.read64(state + 40))
        self.run(35109548, 35109596)
        assert self.x(0) == panel and self.string(self.x(1)) == display
        assert self.string(self.x(3)) == outgoing
        return (outgoing, list(self.exist_queries))

    def replay_list(self, voice):
        self.setup()
        ptr = self.new(voice)
        self.x(23, ptr)
        if not voice:
            self.run(37348584, 37348748)
            assert self.x(25) == 0
            return []
        self.run(37348584, 37348716)
        saved_list = self.x(25)
        assert self.read32(saved_list + 24) == 1
        assert self.read64(self.read64(saved_list + 16) + 32) == ptr
        entry = self.alloc(bytes(256))
        self.write64(entry + 208, saved_list)
        self.x(20, entry)
        self.run(37271980, 37272008)
        array = self.x(0)
        assert self.read64(array + 24) == 1
        self.x(21, array)
        self.x(22, self.fake_class)
        pair = self.alloc(struct.pack('<QQ', self.base + 35109908, 0))
        self.x(0, pair)
        self.run(37272296, 37272324)
        assert self.x(1) == array
        result = self.string(self.read64(array + 32))
        assert result == voice
        return [result]

def verify(raw, original, baseline, fixed, metadata, plan, bases=(485331304448, 502511173632)):
    voices = catalog_voices((WORK / 'original/catalog.bin').read_bytes())
    cases = []
    controls = ['', None, 'EV01_0171', '中文原样', MARK + '无编号', '无显示' + MARK]
    for base in bases:
        p = RepairProbe(raw, original, fixed, metadata, voices, base)
        for row in plan:
            key, display, fallbacks = p.choice(row['candidate'], row['kind'])
            assert key == row['key'] and display == row['display'] and (not fallbacks)
        for kind in ('CSelectSet', 'CSelectSightSet'):
            for text in controls:
                key, display, fallbacks = p.choice(text, kind)
                assert key == text and display == '原生查询回退' and (len(fallbacks) == 1)
                assert fallbacks[0][0] == p.fake_class and fallbacks[0][2] == p.class_slot and (fallbacks[0][3] == 0)
        samples = [sorted(voices)[0], next((v for v in sorted(voices) if v.endswith('z'))), 'missing_voice_0001', '']
        for voice in samples + [samples[0] + '.wav']:
            path, exists = p.native_exists_key(voice)
            assert path == 'Naninovel/Voice/' + voice.split('.')[0]
            assert exists == (voice.split('.')[0] in voices)
        for voice in samples:
            for suspended in (False, True):
                output, queries = p.log_gate(voice, '这是中文台词，保留{{GivenName}}。', suspended)
                expected = voice if voice in voices else ''
                assert queries == [voice] and output == expected
                assert p.replay_list(output) == ([voice] if voice in voices else [])
                cases.append({'base': hex(base), 'voice': voice, 'suspended': suspended, 'query_uses_saved_voice': True, 'saved_and_replay_argument': output})
        del p
        gc.collect()
        progress(f'隔离CPU核验完成：基址{base:#x}，347个选项及原样回退、Log成功/缺失/异步恢复和重播参数通过。')
    p = RepairProbe(raw, original, baseline, metadata, voices, bases[0])
    voice = sorted(voices)[0]
    output, queries = p.log_gate(voice, '这是中文台词。')
    assert queries == ['这是中文台词。'] and output == ''
    oldkey, olddisplay, oldcalls = p.choice(plan[0]['display'], plan[0]['kind'])
    assert oldkey == plan[0]['display'] and oldcalls
    del p
    gc.collect()
    return {'status': 'PASS', 'choice_cases': len(plan) * len(bases), 'choice_legacy_controls': len(controls) * 2 * len(bases), 'startup_slots_per_base': 474, 'log_cases': cases, 'old_log_bug_reproduced': True, 'old_choice_goto_contains_chinese_reproduced': True, 'native_voice_path_normalization_cases': 5 * len(bases), 'runtime_tested': False, 'stubs': ['managed substring/concat/character search/null checks', 'GetMessage fallback boundary', 'Addressables existence result from parsed original catalog', 'async awaiter completion/suspension', 'GC write barrier', 'list allocation/constructor/ToArray'], 'not_tested': ['game startup on hardware', 'audio decoding/output', 'controller/UI interaction', 'save loading']}

def main():
    raw, original, baseline = load_native()
    fixed = image_tools.apply_patch(original, image_tools.parse_patch((STAGE / IPS).read_bytes()))
    with zipfile.ZipFile(BASE) as z:
        metadata = z.read(META)
    plan = json.loads((STAGE / 'choice_plan.json').read_text('utf-8'))
    report = verify(raw, original, baseline, fixed, metadata, plan)
    dump(STAGE / 'cpu_report.json', report)
    print(json.dumps({k: v for k, v in report.items() if k != 'log_cases'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
