"""Read-only Unity PSV GXM binding evidence, never execute the engine."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import json
import struct
import sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_ad54dfd7e1'), _ptp_config.value('input_26e5656bb8')]
from empty_common import save, sha
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

def thumb_calls(raw, offset, va, size, targets):
    result = []
    for at in range(offset, offset + size - 3, 2):
        a, b = struct.unpack_from('<HH', raw, at)
        if a & 63488 != 61440 or not (b & 53248 == 53248 or b & 53249 == 49152):
            continue
        sign = a >> 10 & 1
        i1 = 1 ^ b >> 13 & 1 ^ sign
        i2 = 1 ^ b >> 11 & 1 ^ sign
        delta = sign << 24 | i1 << 23 | i2 << 22 | (a & 1023) << 12 | (b & 2047) << 1
        if sign:
            delta -= 1 << 25
        address = va + at - offset
        target = (address + 4 if b & 4096 else address + 4 & ~3) + delta
        if target in targets:
            result.append(dict(file=at, address=address, target=target, name=targets[target]))
    return result

def main():
    path = Path(_ptp_config.value('input_2eac3ae758'))
    raw = path.read_bytes()
    assert sha(raw) == '0452006bcef11cb1b125795529128291bc7aea002b1a095f695e7909652a1faa'
    assert raw == Path(_ptp_config.value('input_b779788eb6')).read_bytes()
    imports = json.loads((ROOT / 'unity_eboot_imports.json').read_text('utf8'))
    nids = {2662610959: 'sceGxmSetVertexTexture', 700665333: 'sceGxmSetFragmentTexture'}
    targets = {}
    for lib in imports['imports']:
        if lib.get('library') == 'SceGxm':
            for nid, entry in zip(lib['function_nids'], lib['function_entries']):
                if nid in nids:
                    targets[entry & ~1] = nids[nid]
    assert len(targets) == 2
    header = struct.unpack_from('<8I', raw, 52)
    reloc = struct.unpack_from('<8I', raw, 52 + 32 * 2)
    assert reloc[0] == 1610612736 and reloc[4] % 12 == 0
    calls = []
    for at in range(reloc[1], reloc[1] + reloc[4], 12):
        bits, addend, offset = struct.unpack_from('<III', raw, at)
        if bits & 15 or bits >> 8 & 255 != 47 or bits >> 16 & 15:
            continue
        target = header[2] + addend
        if target in targets:
            calls.append(dict(file=header[1] + offset, address=header[2] + offset, target=target, name=targets[target], relocation_file=at))
    assert {r['name'] for r in calls} == set(nids.values())
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    text = []
    for row in calls:
        left, right = (max(row['file'] - 16, header[1]), row['file'] + 44)
        text.append(f"\n{row['name']} call {row['address']:#x}\n")
        for ins in md.disasm(raw[left:right], header[2] + left - header[1]):
            text.append(f'{ins.address:08x}: {ins.mnemonic:12} {ins.op_str}\n')
    (ROOT / 'unity_vertex_fragment_texture_calls.txt').write_text(''.join(text), 'utf8')
    save(ROOT / 'engine-binding-evidence.json', dict(status='PASS_STATIC_BOTH_TEXTURE_STAGE_CALLS_FOUND', source=str(path), sha256=sha(raw), identical_engine_in_both_titles=True, import_targets=targets, call_sites=calls, scope='Relocated MOVW/MOVT import use; stage1 vertex/stage2 fragment path independently disassembled', runtime_tested=False, gpu_tested=False))
    print(json.dumps(calls, indent=2))
if __name__ == '__main__':
    main()
