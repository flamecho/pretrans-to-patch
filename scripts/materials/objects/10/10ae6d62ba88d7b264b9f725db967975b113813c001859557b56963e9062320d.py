import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_67b661ad7c'))
from revision_common import *
from digit_scd import decompress_lzs, compress_lzs_literals, parse_container, parse_entries, iter_commands, parse_message, rebuild_scd
import gzip, zipfile, struct

def rewrite(plain, updates):
    _, off, size = parse_container(plain)
    stream = bytearray()
    for start, end, op, payload in iter_commands(plain[off:off + size]):
        if start in updates:
            assert op == 16
            name, text = updates[start]
            m = parse_message(payload)
            old_name = m['name']
            old_text = m['text']
            nuls_name = len(old_name) - len(old_name.rstrip(b'\x00'))
            nuls_text = len(old_text) - len(old_text.rstrip(b'\x00'))
            name = name.encode('utf8') + b'\x00' * nuls_name
            text = text.encode('utf8') + b'\x00' * nuls_text
            payload = payload[:m['name_length_position']] + struct.pack('<H', len(name)) + name + struct.pack('<H', len(text)) + text + m['padding']
        stream += struct.pack('<HH', op, 4 + len(payload)) + payload
    return rebuild_scd(plain, stream)

def main():
    reviewed = json.loads(gzip.decompress((WORK / 'wrapped-reviewed-messages.json.gz').read_bytes()))
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf8'))
    original_records = json.loads(gzip.decompress((WORK / 'baseline_messages.json.gz').read_bytes()))
    by_file = {}
    old_file = {}
    for r in reviewed:
        by_file.setdefault(r['file'], []).append(r)
    for r in original_records:
        if r['opcode'] == 16:
            old_file.setdefault(r['file'], []).append(r)
    payload_root = WORK / 'release_payload/atmosphere/contents/01009a60205de000/romfs/Data/SCD'
    payload_root.mkdir(parents=True, exist_ok=True)
    audit = []
    with zipfile.ZipFile(intake['baseline']['path']) as archive:
        for number, (filename, rows) in enumerate(sorted(by_file.items()), 1):
            member = 'atmosphere/contents/01009a60205de000/romfs/Data/SCD/' + filename
            compressed = archive.read(member)
            plain = decompress_lzs(compressed)
            _, off, size = parse_container(plain)
            commands = list(iter_commands(plain[off:off + size]))
            commands_by_offset = {s: (e, o, p) for s, e, o, p in commands}
            active = [(s, p) for s, e, o, p in commands if o == 16]
            assert len(active) == len(rows) == len(old_file[filename])
            updates = {}
            undo = {}
            for (s, p), r, baseline in zip(active, rows, old_file[filename], strict=True):
                m = parse_message(p)
                assert m['text'].decode('utf8').rstrip('\x00') == r['baseline'] == baseline['text']
                assert m['name'].decode('utf8').rstrip('\x00') == r['translated_name'] == baseline['name']
                assert r['wrapped'].replace('\\', '') == r['frozen']
                updates[s] = (r['name_frozen'], r['wrapped'])
            built = rewrite(plain, updates)
            _, new_off, new_size = parse_container(built)
            new_commands = list(iter_commands(built[new_off:new_off + new_size]))
            assert [o for _, _, o, _ in commands] == [o for _, _, o, _ in new_commands]
            cursor = 0
            inverse = {}
            for (a, b, o, p), (c, d, n, q) in zip(commands, new_commands, strict=True):
                assert o == n
                if o != 16:
                    assert p == q
                else:
                    m = parse_message(p)
                    z = parse_message(q)
                    r = rows[cursor]
                    cursor += 1
                    assert z['text'].decode('utf8').rstrip('\x00') == r['wrapped']
                    assert z['name'].decode('utf8').rstrip('\x00') == r['name_frozen']
                    assert p[:m['name_length_position']] == q[:z['name_length_position']]
                    assert m['padding'] == z['padding']
                    inverse[c] = (m['name'].decode('utf8').rstrip('\x00'), m['text'].decode('utf8').rstrip('\x00'))
            assert rewrite(built, inverse) == plain, filename
            output = compress_lzs_literals(built)
            assert decompress_lzs(output) == built
            (payload_root / filename).write_bytes(output)
            audit.append({'file': filename, 'messages': len(rows), 'baseline_lzs_sha256': sha(compressed), 'baseline_scd_sha256': sha(plain), 'output_lzs_sha256': sha(output), 'output_scd_sha256': sha(built), 'output_lzs_bytes': len(output), 'nonmessage_commands_identical': True, 'voice_and_message_headers_preserved': True, 'inverse_baseline_exact': True})
            if number % 70 == 0:
                print('SCD build and inverse', number, '/', len(by_file), flush=True)
    save(REPORT / 'script-build-validation.json', {'scripts': audit, 'count': len(audit), 'messages': len(reviewed), 'runtime_tested': False, 'full_text_frozen_then_soft_wrap_only': True, 'page_boundaries_preserved': True})
    progress(f'{len(audit)}份脚本重建及逆变换通过，{len(reviewed)}页均与冻结正文逐字一致；语音登记及所有非正文指令保持。最终补丁仍在组装，尚未交付。')
if __name__ == '__main__':
    main()
