"""Read final ZIP and independently count rendered glyphs in every page."""
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_7b1d84b712'))
sys.path.insert(0, _ptp_config.value('input_f72d117f95'))
from wrap_common import *
from digit_scd import decompress_lzs, parse_container, iter_commands, parse_message, parse_entries
from build_revision_scripts import rewrite
from verify_switch_patch_zip import verify as verify_zip
import collections
import gzip
import re
import struct
import zipfile

def stream(data):
    _, offset, size = parse_container(data)
    return list(iter_commands(data[offset:offset + size]))

def main():
    candidate = json.loads((REPORT / 'release-candidate.json').read_text('utf8'))
    target = Path(candidate['path'])
    assert target.stat().st_size == candidate['bytes']
    assert sha(target.read_bytes()) == candidate['sha256']
    assert sha(BASELINE.read_bytes()) == BASELINE_SHA
    zip_audit = verify_zip(str(target), 'SHA256SUMS.txt', ['atmosphere/'])
    rows = json.loads(gzip.decompress((WORK / 'planned-23-pages.json.gz').read_bytes()))
    expected = collections.defaultdict(list)
    for row in rows:
        expected[row['file']].append(row)
    approved = json.loads((REPORT / 'semantic-review-freeze.json').read_text('utf8'))
    assert sha((WORK / 'planned-23-pages.json.gz').read_bytes()) == approved['planned_pages_sha256']
    metrics_raw = (PRIOR_WORK / 'full_fonts/KERNING.BIN').read_bytes()
    original_fonts = json.loads((PRIOR_REPORT / 'complete-font-independent-verification.json').read_text('utf8'))
    assert sha(metrics_raw) == original_fonts['profiles'][0]['map_sha256']
    kerning = {}
    for i in range(struct.unpack_from('<I', metrics_raw)[0]):
        start = 4 + i * 28
        k = struct.unpack_from('<I', metrics_raw, start)[0]
        kerning[k] = struct.unpack_from('<H', metrics_raw, start + 8)[0]
    counts = collections.Counter()
    max_chars = max_width = 0
    scripts = []
    changed_payloads = []
    invariant_payloads = []
    closers = set('。，！？；：、）》」』】〕〉％…—～,.!?;:)]}>”’')
    openers = set('（《「『【〔〈([{<“‘')
    with zipfile.ZipFile(target) as package, zipfile.ZipFile(BASELINE) as old:
        assert len(package.namelist()) == len({n.casefold() for n in package.namelist()})
        members = {n for n in package.namelist() if n.startswith(PREFIX) and (not n.endswith('/'))}
        old_members = {n for n in old.namelist() if n.startswith(PREFIX) and (not n.endswith('/'))}
        assert members == old_members and len(members) == 358
        delivery = json.loads(package.read('文档/补丁构建清单.json').decode('utf8'))
        assert delivery['version'] == '1.1.1' and len(delivery['payload']) == 358
        assert {e['path'] for e in delivery['payload']} == members
        for entry in delivery['payload']:
            data = package.read(entry['path'])
            assert len(data) == entry['bytes'] and sha(data) == entry['sha256']
        for member in sorted(members):
            packed = package.read(member)
            original_packed = old.read(member)
            if packed != original_packed:
                assert '/romfs/Data/SCD/' in member
                changed_payloads.append(member)
            else:
                invariant_payloads.append({'path': member, 'sha256': sha(packed)})
            if '/romfs/Data/SCD/' not in member:
                assert packed == original_packed
                continue
            filename = member.rsplit('/', 1)[1]
            plain = decompress_lzs(packed)
            baseline = decompress_lzs(original_packed)
            before = stream(baseline)
            after = stream(plain)
            assert len(before) == len(after)
            inverse = {}
            cursor = 0
            changed_pages = 0
            for original_command, current_command in zip(before, after, strict=True):
                os, oe, op, old_payload = original_command
                start, end, code, payload = current_command
                assert op == code
                if code != 16:
                    assert payload == old_payload
                    counts['voice_commands'] += code == 17
                    counts['nonmessage_commands'] += 1
                    continue
                row = expected[filename][cursor]
                assert row['message_index'] == cursor and row['offset'] == os
                cursor += 1
                old_message, message = (parse_message(old_payload), parse_message(payload))
                text = message['text'].decode('utf8').rstrip('\x00')
                old_text = old_message['text'].decode('utf8').rstrip('\x00')
                name = message['name'].decode('utf8').rstrip('\x00')
                assert name == row['name'] and message['name'] == old_message['name']
                assert (text, old_text) == (row['wrapped'], row['baseline'])
                flat = text.replace('\\', '')
                assert flat == old_text.replace('\\', '') == row['frozen']
                assert '�' not in text + name
                for control in '#$@~^&':
                    assert [i for i, c in enumerate(flat) if c == control] == [i for i, c in enumerate(row['frozen']) if c == control]
                assert payload[:message['name_length_position']] == old_payload[:old_message['name_length_position']]
                assert message['padding'] == old_message['padding']
                lines = text.split('\\')
                assert 1 <= len(lines) <= 3 and all(lines)
                counts['rows_' + str(len(lines))] += 1
                for number, line in enumerate(lines):
                    rendered = []
                    for char in line:
                        if char == '&':
                            rendered.extend('纮可纮可纮可')
                        elif char not in '#$@~^':
                            rendered.append(char)
                    assert len(rendered) <= 23, (filename, cursor, line)
                    assert rendered
                    width = 8
                    for char in rendered:
                        k = int.from_bytes(char.encode('utf8').ljust(3, b'\x00'), 'big')
                        assert k in kerning, (char, filename, cursor)
                        width += kerning[k] - 8
                    assert width <= 815
                    max_chars = max(max_chars, len(rendered))
                    max_width = max(max_width, width)
                    if number:
                        assert rendered[0] not in closers
                    if number < len(lines) - 1:
                        assert rendered[-1] not in openers
                        assert line[-1] not in '#$@~^'
                        assert lines[number + 1][0] not in '#$@~^'
                inverse[start] = (old_message['name'].decode('utf8').rstrip('\x00'), old_text)
                changed_pages += text != old_text
                counts['changed_pages'] += text != old_text
                counts['pages'] += 1
                counts['dynamic_names'] += text.count('&')
                counts['emphasis_controls'] += text.count('#')
                counts['soft_breaks'] += text.count('\\')
            assert cursor == len(expected[filename])
            assert rewrite(plain, inverse) == baseline, filename
            bo, bs, bentries = parse_entries(baseline)
            ao, az, aentries = parse_entries(plain)
            assert bo == ao and len(bentries) == len(aentries)
            for b, a in zip(bentries, aentries, strict=True):
                assert (b[0], b[1], b[2], b[4], b[5]) == (a[0], a[1], a[2], a[4], a[5])
                assert baseline[b[3]:b[3] + b[4]] == plain[a[3]:a[3] + a[4]]
            scripts.append({'file': filename, 'messages': cursor, 'changed_pages': changed_pages, 'inverse_v110_exact': True, 'sha256': sha(packed)})
        assert counts['pages'] == 35372 and len(scripts) == 355
        assert counts['changed_pages'] == approved['changed_pages']
    result = {'status': 'PASS_STATIC_READBACK', 'checked_at': now(), **{k: candidate[k] for k in ('path', 'bytes', 'sha256', 'version')}, 'zip_verification': zip_audit, 'baseline_sha256': BASELINE_SHA, 'counts': dict(counts), 'scripts': scripts, 'changed_runtime_files': len(changed_payloads), 'changed_payloads': changed_payloads, 'byte_identical_runtime_files': len(invariant_payloads), 'invariant_payloads': invariant_payloads, 'character_cap': 23, 'maximum_measured_glyphs': max_chars, 'name_budget_glyphs': 6, 'maximum_measured_line_width': max_width, 'width_budget': 815, 'maximum_rows': 3, 'core_fonts_main_control_identical_to_v110': True, 'all_message_flattened_text_exact': True, 'all_controls_and_page_boundaries_preserved': True, 'runtime_tested': False, 'final_release_accepted': False, 'limitations': ['Static readback only. New package has not been launched.', 'Custom-name counting reserves six glyphs per native macro.', '815 logical pixels remains the inherited conservative release width.']}
    save(REPORT / 'final-package-verification.json', result)
    save(target.with_suffix('.验收报告.json'), result)
    candidate.update(final_zip_readback='PASS_STATIC_READBACK', verified_at=now())
    save(REPORT / 'release-candidate.json', candidate)
    progress(f'最终ZIP回读通过，35,372页最长{max_chars}字、最多三行；{len(changed_payloads)}份脚本变化，冻结正文、姓名控制位置、分支语音及逆变换全部通过。准备更新Eden。')
    print(json.dumps({k: result[k] for k in ('status', 'counts', 'changed_runtime_files', 'maximum_measured_glyphs', 'maximum_measured_line_width')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
