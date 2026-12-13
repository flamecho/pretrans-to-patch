"""Execute this game's native CMsg branches in an isolated AArch64 CPU.

No game is launched. Managed string operations, async completion, name-setting
query, author lookup, warning logging and GC barrier are explicit test stubs.
Native field selection, both fallback continuations, actor-ID parsing decisions,
FormatTextId/FormatVoiceID, and both injected hooks execute real instructions.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import gc
import json
from pathlib import Path
import struct
import sys
import zipfile
from unicorn import UC_HOOK_CODE
from unicorn import arm64_const as reg
from audit_voice_route_revision_20261205 import progress, dump, expected_route, text_id
from build_voice_native_hooks_20261205 import build, BASELINE, IPS_MEMBER
from probe_and_fix_literal_initialization_20261205 import Probe, POOL_START, GUARD
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'nameplate_voice_revision_20261205'

class VoiceProbe(Probe):

    def __init__(self, raw, source, image, metadata, voices, base):
        super().__init__(raw, source, image, metadata, base)
        self.voices, self.custom, self.pending = (voices, False, False)
        self.exist_queries, self.barriers = ([], [])
        self.fake_class = self.alloc(bytes(256))
        self.mu.mem_write(self.fake_class + 228, struct.pack('<I', 1))
        self.class_slot = self.alloc(struct.pack('<Q', self.fake_class))
        self.mu.mem_write(base + 121272760, b'\x01\x01')
        for got in (116946864, 116955792, 116955816, 116955800, 116955808):
            slot = self.qword(got) - base
            self.initialize(slot)
        self.mu.mem_write(base + 116276008, struct.pack('<Q', self.class_slot))
        self.constants = {hex(got): self.string(self.qword(self.qword(got) - base)) for got in (116946864, 116955792, 116955816)}
        for address in (71651904, 34762560, 69867872, 69868768, 69864896, 69895680, 69884224, 69817088, 69898672, 69898832, 34746480, 55076192, 57641248, 57641520, 35104736, 5635376, 82966368):
            self.mu.hook_add(UC_HOOK_CODE, self.stub, begin=base + address, end=base + address)
        self.workspace_start = self.heap_offset

    def alloc(self, content):
        pointer = self.heap_base + self.heap_offset
        self.heap_offset += len(content) + 15 & ~15
        self.mu.mem_write(pointer, content)
        return pointer

    def new(self, value):
        data = value.encode('utf-16-le')
        return self.alloc(struct.pack('<QQI', self.heap_base, 0, len(data) // 2) + data + b'\x00\x00')

    def string(self, pointer):
        length = struct.unpack('<I', self.mu.mem_read(pointer + 16, 4))[0]
        assert length < 200000
        return bytes(self.mu.mem_read(pointer + 20, length * 2)).decode('utf-16-le')

    def x(self, index):
        return self.mu.reg_read(getattr(reg, f'UC_ARM64_REG_X{index}'))

    def stub(self, mu, address, size, data):
        relative, result = (address - self.base, None)
        x0, x1, x2 = (self.x(0), self.x(1), self.x(2))
        if relative == 71651904:
            value = self.string(x0)
            try:
                number = int(value)
                valid = -(1 << 31) <= number < 1 << 31
            except ValueError:
                number, valid = (0, False)
            mu.mem_write(x1, struct.pack('<i', number if valid else 0))
            result = int(valid)
        elif relative == 34762560:
            result = int(not self.custom)
        elif relative == 69867872:
            result = int(self.string(x0).startswith(self.string(x1)))
        elif relative == 69868768:
            result = int(self.string(x0).startswith(chr(x1)))
        elif relative == 69864896:
            result = int(self.string(x0).endswith(self.string(x1)))
        elif relative == 69895680:
            result = self.new(self.string(x0)[x1:])
        elif relative == 69884224:
            result = self.new(self.string(x0)[x1:x1 + x2])
        elif relative == 69817088:
            result = self.new(self.string(x0) + self.string(x1))
        elif relative == 69898672:
            result = int(self.string(x1) in self.string(x0))
        elif relative == 69898832:
            result = self.string(x0).find(chr(x1)) & 4294967295
        elif relative == 34746480:
            voice = self.string(x0)
            self.exist_queries.append(voice)
            self.pending = voice in self.voices
            result = int(self.pending)
            mu.reg_write(reg.UC_ARM64_REG_X1, 0)
        elif relative == 55076192:
            pass
        elif relative == 57641248:
            result = int(not self.suspend)
        elif relative == 57641520:
            result = int(self.pending)
        elif relative == 5635376:
            self.barriers.append((x0, x1))
        elif relative in (35104736, 82966368):
            pass
        else:
            raise AssertionError(hex(relative))
        if result is not None:
            mu.reg_write(reg.UC_ARM64_REG_X0, result)
        mu.reg_write(reg.UC_ARM64_REG_PC, mu.reg_read(reg.UC_ARM64_REG_X30))

    def route(self, value, custom, suspend=False):
        self.custom, self.suspend = (custom, suspend)
        self.heap_offset = self.workspace_start
        self.exist_queries, self.barriers = ([], [])
        parts = value.split(',')
        strings = [self.new(part) for part in parts]
        array = self.alloc(struct.pack('<4Q', self.heap_base, 0, 0, len(parts)) + struct.pack(f'<{len(parts)}Q', *strings))
        instance, state = (self.alloc(bytes(256)), self.alloc(bytes(256)))
        self.mu.mem_write(instance + 152, struct.pack('<Q', array))
        self.mu.mem_write(state + 32, struct.pack('<Q', instance))
        stack = self.stack_base + 1044480
        self.mu.reg_write(reg.UC_ARM64_REG_SP, stack)
        self.mu.reg_write(reg.UC_ARM64_REG_X19, state)
        self.mu.reg_write(reg.UC_ARM64_REG_X20, instance)
        self.mu.reg_write(reg.UC_ARM64_REG_X21, instance + 152)
        self.mu.reg_write(reg.UC_ARM64_REG_X22, self.class_slot)
        self.mu.reg_write(reg.UC_ARM64_REG_X29, stack + 32)
        stop = 35120824
        suspend_pc = None
        hook = None
        if suspend and custom:

            def pause(mu, address, size, data):
                nonlocal suspend_pc
                suspend_pc = address - self.base
                mu.emu_stop()
            hook = self.mu.hook_add(UC_HOOK_CODE, pause, begin=self.base + 35121804, end=self.base + 35121804)
            hook2 = self.mu.hook_add(UC_HOOK_CODE, pause, begin=self.base + 35122060, end=self.base + 35122060)
        self.mu.emu_start(self.base + 35121072, self.base + stop, count=5000)
        if hook is not None:
            self.mu.hook_del(hook)
            self.mu.hook_del(hook2)
            assert suspend_pc in (35121804, 35122060)
            resume = 35120492 if suspend_pc == 35121804 else 35120628
            self.mu.emu_start(self.base + resume, self.base + stop, count=5000)
        assert self.mu.reg_read(reg.UC_ARM64_REG_PC) == self.base + stop
        assert self.mu.reg_read(reg.UC_ARM64_REG_SP) == stack
        assert self.mu.reg_read(reg.UC_ARM64_REG_X20) == instance
        voice_pointer = struct.unpack('<Q', self.mu.mem_read(instance + 184, 8))[0]
        display_pointer = struct.unpack('<Q', self.mu.mem_read(instance + 176, 8))[0]
        actor, voice_actor = struct.unpack('<ii', self.mu.mem_read(instance + 160, 8))
        result = {'voice': self.string(voice_pointer), 'display': self.string(display_pointer), 'actor': actor, 'voice_actor': voice_actor, 'exist_queries': list(self.exist_queries), 'suspended': suspend_pc is not None}
        if len(parts) == 6 and parts[3] in ('~KV2', '~KV3'):
            assert (instance + 176, display_pointer) in self.barriers
        self.mu.reg_write(reg.UC_ARM64_REG_X19, state)
        self.mu.emu_start(self.base + 35111140, self.base + 35106096, count=4)
        assert self.x(0) == instance and self.x(1) == voice_pointer
        result['playback_native_argument_matches_saved_voice'] = True
        self.mu.reg_write(reg.UC_ARM64_REG_X24, instance)
        self.mu.emu_start(self.base + 35109016, self.base + 35109056, count=2)
        assert self.x(20) == voice_pointer
        result['backlog_native_read_matches_saved_voice'] = True
        return result

def candidate_string(original, baseline):
    source, current = (original.split(','), baseline.split(','))
    parts = source + ([''] if len(source) == 2 else [])
    parts += [f'~KV{len(source)}', text_id(current[1]), text_id(current[2] if len(current) == 3 else current[1])]
    return ','.join(parts)

def verify(raw, source, baseline_image, candidate_image, metadata, *, report_name='voice_cpu_probe.json', bases=None):
    plan = json.loads((WORK / 'voice_route_frozen_plan.json').read_text('utf-8'))
    voices = set(json.loads((WORK / 'original_audio_catalog_inventory.json').read_text('utf-8'))['voice_ids'])
    selected = {}
    for row in plan['records']:
        parts = row['original'].split(',')
        key = (len(parts), parts[0] == '-1', row['default_audio_exists'], row['voice_default'] != row['voice_custom'], parts[1].startswith('@'))
        selected.setdefault(key, row)
    cases = [{'label': f'corpus_{index}', 'original': row['original'], 'baseline': row['baseline'], 'candidate': row['candidate']} for index, row in enumerate(selected.values())]
    for actor, first, alternate in [(176, '@176_0001', None), (-1, '176_0001', None), (-1, 'EV01_0244', None), (176, '176_0001', '@176_0001z'), (176, '176_0001', 'missing_0001z'), (176, '176_0001z', None)]:
        original = f'{actor},{first}' + (f',{alternate}' if alternate else '')
        visible = f'{actor},『中文{{GivenName}}……』' + (f',{alternate}' if alternate else '')
        cases.append({'label': 'synthetic_control', 'original': original, 'baseline': visible, 'candidate': candidate_string(original, visible)})
    results = []
    for base in bases or [485331304448, 519691042816]:
        source_results, negative_results = ([], [])
        cpu = VoiceProbe(raw, source, baseline_image, metadata, voices, base)
        constants = cpu.constants
        assert list(constants.values()) == ['@', 'z', 'EV']
        for case in cases:
            for custom, suspend in [(False, False), (True, False), (True, True)]:
                source_results.append(cpu.route(case['original'], custom, suspend))
                negative_results.append(cpu.route(case['baseline'], custom, suspend))
        del cpu
        gc.collect()
        cpu = VoiceProbe(raw, source, candidate_image, metadata, voices, base)
        for index, case in enumerate(cases):
            for mode, (custom, suspend) in enumerate([(False, False), (True, False), (True, True)]):
                before, old = (source_results[index * 3 + mode], negative_results[index * 3 + mode])
                after = cpu.route(case['candidate'], custom, suspend)
                assert after['voice'] == before['voice'], (case, before, after)
                assert after['actor'] == before['actor'] and after['voice_actor'] == before['voice_actor']
                assert after['exist_queries'] == before['exist_queries']
                assert after['display'] == old['display'], (case, old, after)
                expected = expected_route(case['original'].split(','), custom, voices)
                assert before['voice'] == expected[1]
                unmarked = cpu.route(case['original'], custom, suspend)
                assert unmarked == before
                results.append({'case': case['label'], 'original': case['original'], 'custom': custom, 'suspend': suspend, 'load_base': hex(base), 'voice': after['voice'], 'old_wrong_voice': old['voice'], 'negative_reproduced': old['voice'] != before['voice'], 'status': 'PASS'})
        del cpu
        gc.collect()
        progress(f'原生语音CPU分支检查通过，加载基址{base:#x}，累计{len(results)}项；默认/改名/异步恢复及未标记原指令均已比较。')
    assert any((row['negative_reproduced'] for row in results))
    report = {'status': 'PASS', 'runtime_tested': False, 'test_kind': 'isolated CPU native CMsg branches, not audio playback', 'cases': results, 'stubbed_external_work': __doc__, 'native_constants': constants, 'original_voice_queries_equal': True, 'baseline_display_equal': True, 'native_playback_argument_matches_saved_voice': True, 'unmarked_legacy_path_equal': True}
    dump(WORK / report_name, report)
    return report

def main():
    sys.stdout.reconfigure(encoding='utf-8')
    raw, source, baseline_image, candidate_image, _ = build()
    with zipfile.ZipFile(BASELINE) as archive:
        metadata = archive.read('atmosphere/contents/010090802801A000/romfs/Data/Managed/Metadata/global-metadata.dat')
    report = verify(raw, source, baseline_image, candidate_image, metadata)
    print(json.dumps({'status': report['status'], 'cases': len(report['cases'])}, indent=2))
if __name__ == '__main__':
    main()
