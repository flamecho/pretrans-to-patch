raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import json
import re
import subprocess
import sys
import zlib
from pathlib import Path
WORK = Path(__file__).resolve().parent
PLAIN = WORK / 'plain'
TOOLS = Path(_ptp_config.value('input_5fecc87483'))
EBOOT = WORK / 'source' / 'PSP_GAME' / 'SYSDIR' / 'EBOOT.BIN.dec'
SKILL = Path(_ptp_config.value('input_b6f4f38755'))
sys.path.insert(0, str(SKILL))
import btf_mdf
data = EBOOT.read_bytes()
matches = {m.group(1).decode('ascii') for m in re.finditer(b'ULJM\\d{5}\\x00{1,4}([A-Za-z0-9]{13})\\x00{1,4}', data)}
if len(matches) != 1:
    raise SystemExit(f'Expected exactly one title resource seed; found {len(matches)}')
key = matches.pop()
info_m = PLAIN / 'motion_info.psb.m'
info_psb = PLAIN / 'motion_info.psb'
info_psb.write_bytes(btf_mdf.mdf_decrypt(info_m.read_bytes(), key, info_m.name, 131))
proc = subprocess.run([str(TOOLS / 'PsbDecompile.exe'), str(info_psb)], cwd=PLAIN, capture_output=True, text=True, encoding='utf-8', errors='replace')
(WORK / 'audit' / 'motion_decompile.log').write_text(proc.stdout + '\n' + proc.stderr, encoding='utf-8')
if proc.returncode:
    raise SystemExit(proc.stdout + '\n' + proc.stderr)
info_path = PLAIN / 'motion_info.json'
if not info_path.exists():
    raise SystemExit('Motion info did not decode to JSON')
info = json.loads(info_path.read_text(encoding='utf-8'))
suffix = (info.get('expire_suffix_list') or [''])[0]
body = (PLAIN / 'motion_body.bin').read_bytes()
outdir = PLAIN / 'motion_psb'
outdir.mkdir(exist_ok=True)
results = []
failed = []
for filename, (offset, size) in info['file_info'].items():
    chunk = body[offset:offset + size]
    stream = btf_mdf.keystream(key, filename + suffix, 131)
    payload = bytes((b ^ stream[i % len(stream)] for i, b in enumerate(chunk[8:])))
    try:
        decoded = zlib.decompress(payload)
    except zlib.error as exc:
        failed.append({'filename': filename, 'bytes': size, 'error': str(exc), 'decoded_header': payload[:16].hex()})
        continue
    (outdir / (filename + '.psb')).write_bytes(decoded)
    results.append({'filename': filename, 'bytes': len(decoded), 'header': decoded[:8].hex()})
summary = {'members': len(results), 'failed': len(failed), 'suffix': suffix, 'total_bytes': sum((r['bytes'] for r in results)), 'members_summary': results, 'failed_members': failed}
(WORK / 'audit' / 'motion_extraction_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({k: v for k, v in summary.items() if k != 'members_summary'}, ensure_ascii=False, indent=2))
