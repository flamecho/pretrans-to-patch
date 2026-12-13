"""Apply only the four native instructions approved in the spacing preview."""
from pathlib import Path
import hashlib
import json
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
WORK = Path(__file__).resolve().parent
OUT = WORK / 'spacing0_v031_20261205'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    OUT.mkdir(exist_ok=True)
    record = json.loads((WORK / 'release_record.json').read_text(encoding='utf-8'))
    baseline_zip = Path(record['archive'])
    assert sha(baseline_zip.read_bytes()) == record['sha256']
    before = (WORK / 'main.revision.flat').read_bytes()
    assert sha(before) == record['summary']['patched_flat_sha256']
    after = bytearray(before)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    changes = []
    for offset, op, operands, shift, mask in ((1508292, 'mov', 'w10, #6', 5, 65535), (1539860, 'cmp', 'w9, #6', 10, 4095), (1581848, 'cmp', 'w10, #6', 10, 4095), (1588612, 'mov', 'w10, #6', 5, 65535)):
        word, = struct.unpack_from('<I', before, offset)
        instruction, = md.disasm(before[offset:offset + 4], offset)
        assert (instruction.mnemonic, instruction.op_str) == (op, operands)
        assert word >> shift & mask == 6
        replacement = struct.pack('<I', word & ~(mask << shift))
        revised, = md.disasm(replacement, offset)
        assert revised.mnemonic == op and revised.op_str.endswith('#0')
        after[offset:offset + 4] = replacement
        changes.append({'offset': offset, 'before_hex': before[offset:offset + 4].hex(), 'after_hex': replacement.hex(), 'before': op + ' ' + operands, 'after': revised.mnemonic + ' ' + revised.op_str})
    preview = json.loads((WORK / 'body_spacing_preview_20261205/字距0候选_原生度量.json').read_text(encoding='utf-8'))
    assert [dict(offset=hex(r['offset']), before=r['before'], after=r['after']) for r in changes] == preview['preview_code_edits']
    inverse = bytearray(after)
    for change in changes:
        offset = change['offset']
        inverse[offset:offset + 4] = bytes.fromhex(change['before_hex'])
    assert inverse == before
    target = OUT / 'main.spacing0.flat'
    assert not target.exists()
    target.write_bytes(after)
    freeze = {'layout_fields.jsonl': sha((WORK / 'layout_fields.jsonl').read_bytes()), 'fonts/advfont.ffu': sha((WORK / 'fonts/advfont.ffu').read_bytes()), 'fonts/sysfont.ffu': sha((WORK / 'fonts/sysfont.ffu').read_bytes())}
    manifest = {'baseline_archive': str(baseline_zip), 'baseline_archive_sha256': record['sha256'], 'baseline_image_sha256': sha(before), 'candidate_image_sha256': sha(after), 'source_image_sha256': sha((WORK / 'main.flat').read_bytes()), 'version': '0.3.1', 'spacing_before': 6, 'spacing_after': 0, 'native_instruction_changes': changes, 'inverse_exact': True, 'frozen_inputs': freeze, 'user_preview_approved': True, 'scope': 'Native spacing threshold only; all scripts, soft breaks, tables and glyphs unchanged', 'runtime_tested': False}
    (OUT / 'spacing_change_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
