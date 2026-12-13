"""CPU negative/positive checks for the title's actual CRLF-dependent reader.

Models only the evidenced BlockSearcher scan, not the whole game or parser.
Does not modify resources or the installed game.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import hashlib
import json
import re
import sys
OUT = Path(__file__).resolve().parent
WORK = OUT.parent
sys.path.insert(0, str(WORK))
from project import DEPS, log
sys.path.insert(0, str(DEPS))
import UnityPy

def block_search(raw, wanted, tag='block'):
    """Faithful byte control flow for comments, tag/name matching and CR end.

    IL reference: Scenario.BlockSearcher.Search token0600175a, offsets
    01df..0285 (comments), 028a..03d4 (tag/name), 03d4..0450 (CR end).
    The native loop is bounded. Missing CRLF swallows the rest of a comment-
    headed file; this subset does not claim an out-of-bounds exception.
    """
    comment = '//'.encode('utf-16le')
    crlf = '\r\n'.encode('utf-16le')
    open_tag = '<'.encode('utf-16le')
    tag_bytes = tag.encode('utf-16le')
    quoted = ('"' + wanted + '"').encode('utf-16le') if wanted else None
    end = len(raw)
    p = 0
    comment_spans = []
    while p < end - 4:
        if raw[p:p + 4] == comment:
            comment_start = p
            p += len(comment)
            found_end = False
            while p < end - 4:
                if raw[p:p + 4] == crlf:
                    found_end = True
                    break
                p += 2
            comment_spans.append({'start': comment_start, 'scan_end': p, 'found_crlf': found_end})
            continue
        if raw[p:p + 2] != open_tag:
            p += 2
            continue
        if p + 2 + len(tag_bytes) >= end:
            break
        if raw[p + 2:p + 2 + len(tag_bytes)] != tag_bytes:
            p += 2
            continue
        q = p + 2 + len(tag_bytes)
        matched = False
        while q < end - 1:
            if raw[q:q + 2] == b'\r\x00':
                break
            if quoted is None or (q + len(quoted) <= end and raw[q:q + len(quoted)] == quoted):
                matched = True
                break
            q += 2
        if not matched:
            p += 2
            continue
        while q < end - 1:
            if raw[q:q + 2] == b'\r\x00':
                destination = q + 4
                if raw.startswith(b'\xff\xfe') and destination >= 2:
                    destination -= 2
                return {'result': 1, 'destination_without_bom': destination, 'comment_spans': comment_spans}
            q += 2
        break
    return {'result': 0, 'comment_spans': comment_spans}

def payload(obj):
    return obj.read_typetree()['m_Script'].encode('utf-8', errors='surrogateescape')

def eol_counts(raw):
    text = raw.decode('utf-16')
    return {'crlf': text.count('\r\n'), 'cr': text.count('\r'), 'lf': text.count('\n'), 'bare_lf': text.count('\n') - text.count('\r\n'), 'bare_cr': text.count('\r') - text.count('\r\n')}

def main():
    source_path = WORK / 'psarc/Media/resources.assets'
    release_path = WORK / 'build/Media/resources.assets'
    source = {o.path_id: o for o in UnityPy.load(str(source_path)).objects}
    release = {o.path_id: o for o in UnityPy.load(str(release_path)).objects}
    inventory = json.loads((WORK / 'textasset_inventory.json').read_text('utf-8-sig'))
    scripts = [r for r in inventory if r.get('carrier') == 'script']
    ifdate = [r for r in scripts if r['name'].startswith('ifdata_')]
    assert len(ifdate) == 33
    records = []
    for row in ifdate:
        pid = row['path_id']
        before, after = (payload(source[pid]), payload(release[pid]))
        source_text, target_text = (before.decode('utf-16'), after.decode('utf-16'))
        source_blocks = re.findall('<block\\s+name="([^"]+)"', source_text)
        target_blocks = re.findall('<block\\s+name="([^"]+)"', target_text)
        assert source_blocks and source_blocks == target_blocks, (pid, 'block keys changed')
        assert '\r' not in target_text and '\n' in target_text
        repaired_text = target_text.replace('\n', '\r\n')
        repaired = b'\xff\xfe' + repaired_text.encode('utf-16le')
        tests = []
        for name in source_blocks:
            original_test = block_search(before, name)
            broken_test = block_search(after, name)
            repaired_test = block_search(repaired, name)
            assert original_test['result'] == 1, (pid, name, 'source')
            assert broken_test['result'] == 0, (pid, name, 'negative control')
            assert repaired_test['result'] == 1, (pid, name, 'positive control')
            assert 0 <= repaired_test['destination_without_bom'] <= len(repaired) - 2
            tests.append({'block': name, 'source': original_test['result'], 'release_lf': broken_test['result'], 'same_text_crlf': repaired_test['result']})
        records.append({'path_id': pid, 'name': row['name'], 'source_bytes': len(before), 'release_bytes': len(after), 'source_eol': eol_counts(before), 'release_eol': eol_counts(after), 'same_text_crlf_eol': eol_counts(repaired), 'source_first_lines': source_text[:160], 'release_first_lines': target_text[:160], 'block_keys_identical': True, 'tests': tests, 'negative_control_first_comment': block_search(after, source_blocks[0])['comment_spans'][:1]})
    aggregate = {'source': {'crlf': 0, 'bare_lf': 0, 'bare_cr': 0}, 'release': {'crlf': 0, 'bare_lf': 0, 'bare_cr': 0}}
    changed_scripts = []
    for row in scripts:
        original_bytes = payload(source[row['path_id']])
        release_bytes = payload(release[row['path_id']])
        if original_bytes != release_bytes:
            changed_scripts.append({'path_id': row['path_id'], 'name': row['name'], 'source_eol': eol_counts(original_bytes), 'release_eol': eol_counts(release_bytes)})
        for label, objs in [('source', source), ('release', release)]:
            counts = eol_counts(payload(objs[row['path_id']]))
            for key in aggregate[label]:
                aggregate[label][key] += counts[key]
    report = {'scope': 'Actual TextAsset bytes plus a bounded faithful CPU subset of original BlockSearcher.', 'source_resource': str(source_path), 'release_resource': str(release_path), 'source_sha256': hashlib.sha256(source_path.read_bytes()).hexdigest(), 'release_sha256': hashlib.sha256(release_path.read_bytes()).hexdigest(), 'ifdate_scripts_checked': len(records), 'named_block_tests': sum((len(row['tests']) for row in records)), 'all_original_blocks_found': True, 'all_lf_release_blocks_not_found': True, 'all_same_wording_crlf_blocks_found': True, 'all_original_block_keys_preserved': True, 'aggregate_actual_script_eol': aggregate, 'script_count': len(scripts), 'changed_script_count': len(changed_scripts), 'all_changed_scripts_use_lf_only': all((r['release_eol']['crlf'] == 0 and r['release_eol']['bare_cr'] == 0 for r in changed_scripts)), 'changed_script_eol': changed_scripts, 'readstring_seek_evidence': {'method': 'System.UInt32 IO.StdioFileMediator::ReadString(System.String&)', 'utf16_line_payload_add_il': '0x0037', 'fixed_newline_add_il': '0x004a', 'newline_bytes_added': 4, 'lf_only_position_error_per_completed_line_bytes': 2, 'explanation': 'StreamReader.ReadLine accepts LF, but the independent logical seek position always assumes two UTF16 newline code units. LF files make later saved/searched positions drift.'}, 'important_limits': ['The comment scan has a p < end-4 guard. The negative control proves missing block results, not an out-of-bounds exception.', 'This does not replace game runtime testing or explain the precise missing exception stack.', 'Source memory TextAsset EOL is CRLF. CRCRLF in extracted TXT files is an extraction/write artifact and must not be treated as native source.', 'Existing doubled blank lines in release are separately visible; this check changes only newline encoding in memory and does not approve their layout.'], 'records': records, 'runtime_tested': False, 'resources_written': False, 'installed': False}
    target = OUT / 'native_script_eol_cpu_checks.json'
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    log(f"原生脚本换行CPU负/正对照完成：实际33个IfDate TextAsset共{report['named_block_tests']}{_ptp_config.value('text_data_8e1825209f')}")
    print(json.dumps({k: report[k] for k in ['ifdate_scripts_checked', 'named_block_tests', 'aggregate_actual_script_eol', 'script_count']}, ensure_ascii=False))
if __name__ == '__main__':
    main()
