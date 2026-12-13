"""Execute the game's actual CRILAYLA bit reader on the delivered font stream."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import struct
from pathlib import Path
from hyakki_intake import WORK, REPORT, save_json, progress, sha256
from hyakki_native_cpu import NativeCPU

def main():
    proof = json.loads((REPORT / 'cpk_rebuild_proof_v0.1.2.json').read_text('utf-8'))
    image = (WORK / 'build/translated_EBOOT.elf').read_bytes()[192:]
    results = []
    for row in sorted(proof['members'], key=lambda r: (r['name'] != 'font14a.fnt', r['id'])):
        packed = Path(row['packed_path']).read_bytes()
        expected = Path(row['source_path']).read_bytes()
        assert packed[:8] == b'CRILAYLA'
        size, length = struct.unpack_from('<II', packed, 8)
        assert size + 256 == len(expected) and length + 16 + 256 == len(packed)
        cpu = NativeCPU(image)
        source = cpu.alloc(len(packed) + 16)
        dest = cpu.alloc(len(expected) + 32)
        cpu.uc.mem_write(source, packed)
        result = cpu.call(942068, 0, source + 16, length, dest + 256, size, count=500000000)
        actual = packed[16 + length:] + bytes(cpu.uc.mem_read(dest + 256, size))
        differences = [(i, a, b) for i, (a, b) in enumerate(zip(actual, expected)) if a != b]
        output = {'name': row['name'], 'native_result': result, 'expected_size_minus_256': size, 'expected_sha256': sha256(expected), 'native_decode_sha256': sha256(actual), 'difference_count': len(differences), 'first_differences': differences[:20]}
        results.append(output)
        save_json(REPORT / 'native_crilayla_decode_probe_v0.1.3.json', {'results': results, 'runtime_tested_by_builder': False})
        print(json.dumps(output), flush=True)
        if differences:
            path = WORK / 'build_v0_1_2' / (row['name'] + '.native_decode_diagnostic')
            path.write_bytes(actual)
            break
        progress(f"原生CRILAYLA解码器核对{len(results)}/18份成品字体完整解压字节，当前{row['name']}精确一致。")
if __name__ == '__main__':
    main()
