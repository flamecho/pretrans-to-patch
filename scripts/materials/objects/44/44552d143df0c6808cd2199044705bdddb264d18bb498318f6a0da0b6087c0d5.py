"""Remove the actual native shrink-to-one-line branch; keep Unity width wrapping."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import zipfile
from kaleido_native_tables import memory_image
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_SP, UC_ARM64_REG_X19, UC_ARM64_REG_S0, UC_ARM64_REG_W1, UC_ARM64_REG_CPACR_EL1
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_5c485e1272')
TITLE = '0100AD300B786000'
PC = 1168928
DEST = 1168996
OLD = bytes.fromhex('2d020054')
NEW = struct.pack('<I', 335544320 | (DEST - PC) // 4)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def execute_fit_block(native, width):
    """Execute only the native sizing block, with isolated UI getter/setter stubs."""
    u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    u.mem_map(0, len(native) + 65535 & ~65535)
    u.mem_write(0, bytes(native))
    arena = 1342177280
    u.mem_map(arena, 65536)
    state, adv, text, text_type = [arena + i * 4096 for i in range(4)]
    getter = arena + 20480
    u.mem_write(state + 56, struct.pack('<Q', adv))
    u.mem_write(adv + 176, struct.pack('<Q', text))
    u.mem_write(adv + 220, struct.pack('<I', 32))
    u.mem_write(text, struct.pack('<Q', text_type))
    u.mem_write(text_type + 1536, struct.pack('<QQ', getter, 0))
    u.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20)
    u.reg_write(UC_ARM64_REG_X19, state)
    u.reg_write(UC_ARM64_REG_SP, arena + 65280)
    bits = struct.unpack('<I', struct.pack('<f', float(width)))[0]
    u.reg_write(UC_ARM64_REG_S0, bits)
    sizes = []

    def hook(uc, address, size, userdata):
        if address == getter:
            uc.reg_write(UC_ARM64_REG_S0, bits)
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == 1571248:
            sizes.append(uc.reg_read(UC_ARM64_REG_W1))
            uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_LR))
        elif address == DEST:
            uc.emu_stop()
    u.hook_add(UC_HOOK_CODE, hook)
    u.emu_start(1168916, DEST + 4, count=200)
    assert u.reg_read(UC_ARM64_REG_PC) == DEST
    return sizes

def build():
    nso = (WORK / 'unpacked/exefs/main').read_bytes()
    original = memory_image(nso)
    assert original[PC:PC + 4] == OLD
    assert struct.unpack_from('<f', original, 24263644)[0] == 850.0
    patched = bytearray(original)
    patched[PC:PC + 4] = NEW
    assert [i for i, (a, b) in enumerate(zip(original, patched)) if a != b] == [PC, PC + 1, PC + 3]
    checks = []
    for width in (0, 400, 849, 850, 851, 1024, 1700, 3400, 10000):
        before = execute_fit_block(original, width)
        after = execute_fit_block(patched, width)
        assert before == ([] if width <= 850 else [int(32 * 850 / width)])
        assert after == []
        checks.append({'preferred_width': width, 'old_shrink_calls': before, 'patched_shrink_calls': after, 'patched_font_size': 32})
    ips = b'PATCH' + (PC + 256).to_bytes(3, 'big') + b'\x00\x04' + NEW + b'EOF'
    build_id = nso[64:96].hex().upper()
    assert len(build_id) == 64 and any(nso[64:96])
    proof = {'source_main_sha256': sha(nso), 'main_build_id': build_id, 'method': 'AdvRun.<talkRun>c__IteratorC.MoveNext', 'native_address': hex(PC), 'original_instruction': OLD.hex(), 'replacement_instruction': NEW.hex(), 'branch_destination': hex(DEST), 'observed_logic': 'Each message reset font to 32, then shrank it to int(32*850/preferredWidth).', 'fix': 'Always skip the shrink block; original 850-wide Unity wrapping remains enabled.', 'isolated_native_cpu_checks': checks, 'runtime_tested': False}
    source = WORK / 'repair_v0.2.1.zip'
    output = WORK / 'repair_v0.3.0.zip'
    with zipfile.ZipFile(source) as z:
        payload = {n: z.read(n) for n in z.namelist() if n.startswith('atmosphere/')}
        other = {n: z.read(n) for n in z.namelist() if not n.startswith('atmosphere/')}
    name = f'atmosphere/exefs_patches/Vinculum_zh_140/{build_id}.ips'
    payload[name] = ips
    report = json.loads(other['校验报告.json'])
    report['patch_version'] = '0.3.0'
    report['previous_runtime_feedback'] = '2026-11-22: v0.2.1仍不换行，资源Wrap修改不足，运行验收失败。'
    report['native_runtime_wrap_fix'] = proof
    other['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
    other['原生缩字逻辑修复.json'] = json.dumps(proof, ensure_ascii=False, indent=2).encode('utf-8')
    other['安装说明.txt'] = _ptp_config.value('text_data_5615beb8ef').encode('utf-8')
    other['SHA256SUMS.txt'] = ''.join((sha(b) + '  ' + n + '\n' for n, b in payload.items())).encode('ascii')
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED) as z:
        for n, b in {**payload, **other}.items():
            z.writestr(n, b)
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None
        patch = z.read(name)
        assert patch[:5] == b'PATCH' and patch[-3:] == b'EOF'
        offset = int.from_bytes(patch[5:8], 'big') - 256
        size = int.from_bytes(patch[8:10], 'big')
        assert (offset, size) == (PC, 4) and patch[10:14] == NEW
        assert all((z.read(n) == b for n, b in payload.items()))
    proof['zip_sha256'] = sha(output.read_bytes())
    (WORK / 'repair_v030_native_verification.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print(output, 'files', len(payload), 'BuildID', build_id, flush=True)
    print('native CPU checks', len(checks), 'all passed', proof['zip_sha256'], flush=True)
if __name__ == '__main__':
    build()
