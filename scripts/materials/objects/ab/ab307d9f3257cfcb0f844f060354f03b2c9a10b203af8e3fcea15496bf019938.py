"""Hash-locked XOR delta plus a self-contained Windows installer."""
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import numpy as np
from iso_patch_plan import WORK, sha
RELEASE = WORK / 'release/Jewelic_Nightmare_v1.0.0'

def main():
    plan = json.loads((WORK / 'reports/iso_patch_plan.json').read_text('utf-8'))
    proof = json.loads((WORK / 'reports/iso_reference_proof.json').read_text('utf-8'))
    assert Path(proof['target']).name == 'reference_patched_v100.iso'
    assert sha(proof['target']) == proof['sha256']
    RELEASE.mkdir(parents=True, exist_ok=True)
    delta = RELEASE / 'Jewelic_Nightmare_v1.0.0.jndelta'
    assert not delta.exists()
    regions = sorted([(r['offset'], r['length']) for r in plan['metadata_edits'] + plan['replacements']])
    records = []
    with Path(plan['source']).open('rb') as a, Path(proof['target']).open('rb') as b, delta.open('xb') as out:
        out.write(b'\x00' * 100)
        for start, length in regions:
            records.append(dict(offset=start, length=length))
            out.write(struct.pack('<QQ', start, length))
            a.seek(start)
            b.seek(start)
            cursor = start
            remain = length
            while remain:
                size = min(remain, 4 * 1024 * 1024)
                old = a.read(min(size, max(0, plan['source_bytes'] - cursor)))
                old = old.ljust(size, b'\x00')
                new = b.read(size)
                assert len(new) == size
                mask = np.bitwise_xor(np.frombuffer(old, dtype=np.uint8), np.frombuffer(new, dtype=np.uint8)).tobytes()
                out.write(mask)
                remain -= size
                cursor += size
        out.seek(0)
        out.write(b'JNDELTA1' + struct.pack('<QQ', plan['source_bytes'], plan['target_bytes']) + bytes.fromhex(plan['source_sha256']) + bytes.fromhex(proof['sha256']) + struct.pack('<III', len(records), 1, 0))
    identity = dict(version='1.0.0', disc_id='ULJM06326', source_bytes=plan['source_bytes'], source_sha256=plan['source_sha256'], target_bytes=plan['target_bytes'], target_sha256=proof['sha256'], delta_bytes=delta.stat().st_size, delta_sha256=sha(delta), records=records, runtime_tested=False)
    header = f'''#define SOURCE_SIZE {identity['source_bytes']}ULL\n#define TARGET_SIZE {identity['target_bytes']}ULL\n#define DELTA_SIZE {identity['delta_bytes']}ULL\n#define DELTA_RECORDS {len(records)}u\n#define SOURCE_SHA256 "{identity['source_sha256']}"\n#define TARGET_SHA256 "{identity['target_sha256']}"\n#define DELTA_SHA256 "{identity['delta_sha256']}"\n'''
    (WORK / 'sources/release_identity.h').write_text(header, encoding='ascii')
    exe = RELEASE / 'Jewelic_Nightmare_简体中文补丁_v1.0.0.exe'
    gcc = Path(_ptp_config.value('input_9192a44ec4'))
    subprocess.run([str(gcc), '-O2', '-Wall', '-Wextra', '-municode', '-finput-charset=UTF-8', '-static', '-static-libgcc', '-Wl,--nxcompat,--dynamicbase', str(WORK / 'sources/patch_installer.c'), '-o', str(exe), '-lbcrypt', '-lcomdlg32'], check=True)
    identity['installer_sha256'] = sha(exe)
    (WORK / 'reports/release_identity.json').write_text(json.dumps(identity, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in identity.items() if k != 'records'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
