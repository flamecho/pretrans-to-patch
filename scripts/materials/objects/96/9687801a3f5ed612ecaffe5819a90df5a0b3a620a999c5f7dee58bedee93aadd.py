"""Compare actual serialized TextAsset bytes, never newline-converted exports."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import sys
WORK = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from project import DEPS, log
sys.path.insert(0, str(DEPS))
import UnityPy

def get_scripts(path):
    raw = path.read_bytes()
    env = UnityPy.load(raw)
    records = {}
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        tree = obj.read_typetree()
        payload = tree['m_Script'].encode('utf-8', errors='surrogateescape')
        if not payload.startswith(b'\xff\xfe'):
            continue
        assert len(payload) % 2 == 0
        text = payload[2:].decode('utf-16le')
        crlf = text.count('\r\n')
        records[obj.path_id] = {'path_id': obj.path_id, 'name': tree['m_Name'], 'bytes': len(payload), 'crlf': crlf, 'bare_lf': text.count('\n') - crlf, 'bare_cr': text.count('\r') - crlf, 'text': text, 'first_bytes': payload[:160].hex(), 'text_sha256': hashlib.sha256(payload).hexdigest()}
    return (records, hashlib.sha256(raw).hexdigest())

def main():
    original, original_sha = get_scripts(WORK / 'psarc/Media/resources.assets')
    release, release_sha = get_scripts(WORK / 'build/Media/resources.assets')
    assert original.keys() == release.keys()
    rows = []
    for pid, before in original.items():
        after = release[pid]
        rows.append({'path_id': pid, 'name': before['name'], 'source': {k: v for k, v in before.items() if k not in ['text', 'name', 'path_id']}, 'release': {k: v for k, v in after.items() if k not in ['text', 'name', 'path_id']}, 'source_line_prefix': before['text'][:300], 'release_line_prefix': after['text'][:300], 'source_crlf_became_release_bare_lf': before['crlf'] == after['bare_lf'] and before['bare_lf'] == after['crlf'] == after['bare_cr'] == 0})
    types = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
    consumers = []
    for typ in types:
        if typ['type'] not in ['IO.StdioFileMediator', 'Scenario.BlockSearcher']:
            continue
        for method in typ['methods']:
            if typ['type'] == 'IO.StdioFileMediator' and method['name'] == 'ReadString' or (typ['type'] == 'Scenario.BlockSearcher' and method['name'] == 'Search' and (len(method.get('instructions', []) or []) > 100)):
                consumers.append({'type': typ['type'], **method})
    totals = {}
    for label, data in [('source', original), ('release', release)]:
        totals[label] = {key: sum((r[key] for r in data.values())) for key in ['bytes', 'crlf', 'bare_lf', 'bare_cr']}
        totals[label]['scripts'] = len(data)
        totals[label]['scripts_with_crlf'] = sum((r['crlf'] > 0 for r in data.values()))
        totals[label]['scripts_with_bare_lf'] = sum((r['bare_lf'] > 0 for r in data.values()))
    report = {'scope': 'Actual Unity TextAsset UTF-16 payloads, not exported text files.', 'source_resource_sha256': original_sha, 'release_resource_sha256': release_sha, 'totals': totals, 'scripts_with_exact_crlf_to_lf_count_conversion': sum((r['source_crlf_became_release_bare_lf'] for r in rows)), 'ifdata_examples': [r for r in rows if 'ifdata' in r['name'].lower()][:4], 'rows': rows, 'original_reader_methods': consumers, 'runtime_tested': False, 'conclusion': 'Release converted native UTF-16 CRLF delimiters into bare LF. Native ReadString byte-position accounting and BlockSearcher comment scanning depend on four-byte UTF-16 CRLF. Restore CRLF at serialized payload construction; verify actual packaged bytes and preserve logical text/control/page content.'}
    output = OUT / 'actual_textasset_eol_audit.json'
    assert not output.exists()
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'report': str(output), 'totals': totals, 'exact_conversions': report['scripts_with_exact_crlf_to_lf_count_conversion'], 'example': report['ifdata_examples'][:1]}, ensure_ascii=False, indent=2))
    log('Independent actual-TextAsset EOL audit completed: source/release UTF-16 delimiters were counted directly from serialized payload bytes and native ReadString/BlockSearcher IL retained as evidence. Exported scripts_source files were not used. Restore native CRLF rather than treating LF-only round-trip success as compatibility proof.')
if __name__ == '__main__':
    main()
