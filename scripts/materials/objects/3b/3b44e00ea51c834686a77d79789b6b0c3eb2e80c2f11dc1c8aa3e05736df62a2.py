"""Independent readback of actual PSARC TextAsset bytes for the CRLF repair."""
from pathlib import Path
import hashlib
import json
import sys
WORK = Path(__file__).resolve().parent.parent
OUT = Path(__file__).resolve().parent
CANDIDATE = WORK / 'repair_crlf_resources_20261205'
sys.path.insert(0, str(WORK))
from project import DEPS, log
from title_psarc import Psarc
from write_translated_scripts import control_signature
from extract_visible_records import parse
sys.path.insert(0, str(DEPS))
import UnityPy
EXPECTED_PSARC = '8d3fda9332dee19b98998791a2830185808493a2c8377794e6a80f13cf4abaae'
EXPECTED_RESOURCE = 'a2e0769050a96a4bf361afc792fa4a428145a217c128d2a4200509b98163d262'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def objects(data):
    return {o.path_id: o for o in UnityPy.load(data).objects}

def payload(obj):
    tree = obj.read_typetree()
    data = tree['m_Script'].encode('utf-8', errors='surrogateescape')
    assert data.startswith(b'\xff\xfe') and len(data) % 2 == 0
    return (tree['m_Name'], data, data[2:].decode('utf-16le'))

def main():
    archive = Psarc(CANDIDATE / 'archive.psarc')
    assert sha(archive.raw) == EXPECTED_PSARC
    resource = archive.read('Media/resources.assets')
    assert sha(resource) == EXPECTED_RESOURCE
    assert resource == (CANDIDATE / 'Media/resources.assets').read_bytes()
    actual = objects(resource)
    previous = objects((WORK / 'build/Media/resources.assets').read_bytes())
    original = objects((WORK / 'psarc/Media/resources.assets').read_bytes())
    assert actual.keys() == previous.keys() == original.keys()
    ledger = json.loads((WORK / 'script_build_ledger.json').read_text('utf-8'))
    targets = {r['path_id'] for r in ledger}
    frozen = json.loads((WORK / 'script_translation_frozen.json').read_text('utf-8'))
    expected = {}
    for row in frozen:
        expected.setdefault(row['path_id'], []).append(row)
    inventory = {r['path_id']: r for r in json.loads((WORK / 'textasset_inventory.json').read_text('utf-8'))}
    non_targets = set(actual) - targets
    assert all((actual[pid].get_raw_data() == previous[pid].get_raw_data() for pid in non_targets))
    source_crlf = previous_lf = repaired_crlf = fields = 0
    native_position_exact = 0
    native_final_unterminated = 0
    comment_terminated = 0
    examples = []
    for row in ledger:
        pid = row['path_id']
        name, data, text = payload(actual[pid])
        old_name, _, old = payload(previous[pid])
        source_name, _, source = payload(original[pid])
        assert name == old_name == source_name == row['script']
        assert old.count('\r') == 0
        assert text.replace('\r\n', '\n') == old
        assert '\r' not in text.replace('\r\n', '') and '\n' not in text.replace('\r\n', '')
        assert control_signature(source) == control_signature(text)
        source_crlf += source.count('\r\n')
        previous_lf += old.count('\n')
        repaired_crlf += text.count('\r\n')
        accounted = 2 + sum((len(line.encode('utf-16le')) + 4 for line in text.splitlines()))
        eof_excess = 0 if text.endswith('\r\n') else 4
        source_eof_excess = 0 if source.endswith('\r\n') else 4
        assert eof_excess == source_eof_excess
        assert accounted == len(data) + eof_excess, (pid, accounted, len(data))
        if eof_excess:
            native_final_unterminated += 1
        native_position_exact += 1
        for line in text.splitlines(keepends=True):
            if '//' in line:
                if not line.endswith('\r\n'):
                    assert not source.endswith('\r\n') and line == source.splitlines()[-1], (pid, 'new unterminated comment line')
                    continue
                comment_terminated += 1
        staged = CANDIDATE / 'script_readback' / f'{pid}.txt'
        assert staged.read_bytes() == text.encode('utf-8')
        decoded = parse({**inventory[pid], 'path': str(staged)})
        assert len(decoded) == len(expected[pid])
        for wanted, got in zip(expected[pid], decoded):
            assert (wanted['id'], wanted['role'], wanted['target']) == (got['id'], got['role'], got['source'])
            fields += 1
        if 'ifdata' in name.lower() and len(examples) < 3:
            examples.append({'path_id': pid, 'name': name, 'source_crlf': source.count('\r\n'), 'release_bare_lf': old.count('\n'), 'repaired_crlf': text.count('\r\n'), 'native_readstring_accounted_bytes': accounted, 'actual_payload_bytes': len(data), 'prefix_hex': data[:42].hex()})
    source_archive = Psarc(WORK / 'dec/archive.psarc')
    assert source_archive.names == archive.names
    assert [e['digest'] for e in source_archive.entries] == [e['digest'] for e in archive.entries]
    non_target_members = [n for n in source_archive.names if n != 'Media/resources.assets']
    for name in non_target_members:
        assert source_archive.read(name) == archive.read(name)
        assert source_archive.blocks(source_archive.byname[name]) == archive.blocks(archive.byname[name])
    assert fields == 144033 and len(targets) == 1046
    report = {'status': 'PASS_STATIC_NATIVE_CRLF_READBACK', 'archive': str(CANDIDATE / 'archive.psarc'), 'archive_sha256': EXPECTED_PSARC, 'resource_sha256': EXPECTED_RESOURCE, 'target_scripts': len(targets), 'unchanged_non_target_objects': len(non_targets), 'source_target_script_crlf': source_crlf, 'previous_bare_lf': previous_lf, 'repaired_crlf': repaired_crlf, 'repaired_bare_lf': 0, 'repaired_bare_cr': 0, 'native_readstring_byte_accounting_exact_scripts': native_position_exact, 'native_original_unterminated_final_line_convention_preserved_scripts': native_final_unterminated, 'comment_lines_with_exact_utf16_crlf_terminator': comment_terminated, 'frozen_display_fields_reparsed_exact': fields, 'changes_only_inserting_native_cr_before_existing_lf': True, 'native_controls_names_branches_voice_and_pages_equal_source': True, 'all_non_script_objects_equal_release': True, 'non_target_psarc_members_and_compressed_blocks_equal_source': non_target_members, 'ifdata_examples': examples, 'runtime_tested': False, 'bootability_verified': False, 'limitation': 'Static consumer-compatible EOL repair only; user startup test still required and managed UI translation remains separate.'}
    target = OUT / 'crlf_repair_independent_verification.json'
    assert not target.exists()
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    log('Independent final CRLF PSARC readback passed: all 1046 target scripts contain only native CRLF; ReadString UTF16 line+4 byte accounting matches every payload, comment terminators are bounded, all 144033 frozen fields reparse identically and non-script objects/other PSARC blocks remain unchanged. Runtime test pending.')
if __name__ == '__main__':
    main()
