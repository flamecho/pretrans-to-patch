from pathlib import Path
import sys
import json
import re
import struct
from collections import Counter
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from audit_yamiiro import pak, instructions
if __name__ == '__main__':
    manifest = json.loads((WORK / 'font_preview_v2/font_preview_manifest.json').read_text('utf-8'))
    (WORK / 'font_approval.json').write_text(json.dumps({'approved': True, 'user_message': '可以', 'approved_manifest_sha256': __import__('hashlib').sha256((WORK / 'font_preview_v2/font_preview_manifest.json').read_bytes()).hexdigest(), 'approval_scope': 'Five styles and shown size/weight; proceed with translation, wrap and native patch build', 'runtime_tested': False}, ensure_ascii=False, indent=2), encoding='utf-8')
    rows = json.loads((WORK / 'text_audit/native_strings.json').read_text('utf-8'))
    lines = []
    for i, row in enumerate(rows):
        if row['changed_by_baseline']:
            continue
        lines.append(f"{i:03d} {row['offset']:08x} refs={','.join((hex(r) for r in row['direct_refs']))}  {row['source']!r}")
    (WORK / 'text_audit/native_remaining.txt').write_text('\n'.join(lines), encoding='utf-8')
    print('\n'.join(lines))
    for filename in ('PARAM.PAK', 'SCRIPT.PAK'):
        raw = (WORK / 'resources' / filename).read_bytes()
        layout = pak(raw)
        print(filename, [(n, length) for n, (p, length) in zip(layout['names'], layout['entries']) if filename == 'PARAM.PAK' or n.startswith('_')])
        if filename == 'PARAM.PAK':
            (WORK / 'param_members.json').write_text(json.dumps({n: {'offset': p, 'bytes': length, 'head_hex': raw[p:p + min(length, 40)].hex()} for n, (p, length) in zip(layout['names'], layout['entries'])}, ensure_ascii=False, indent=2), encoding='utf-8')
    originals = json.loads((WORK / 'text_audit/original_fields.json').read_text('utf-8'))
    baseline = json.loads((WORK / 'text_audit/baseline_fields.json').read_text('utf-8'))
    for label, fields in (('original', originals), ('baseline', baseline)):
        texts = [r['text'] for r in fields if r['kind'] == 'message']
        print(label, 'controls', Counter(re.findall('\\$[^\\u3000-\\uffff\\n\\r ]{0,8}', ''.join(texts))).most_common(30))
        print(label, 'linebreaks', Counter((t.count('\n') for t in texts)), 'max', max(map(len, texts)))
