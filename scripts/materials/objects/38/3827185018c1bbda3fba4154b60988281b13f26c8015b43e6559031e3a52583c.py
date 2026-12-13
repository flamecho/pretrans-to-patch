"""Execute only the title's bounded CPU streaming pointer-selection loop."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import json
import struct
import zipfile
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM64, UC_HOOK_CODE, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_PC, UC_ARM64_REG_SP, UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X22, UC_ARM64_REG_X30
from native_bea_stream_guard import asset_nodes, reorder_encoded_payloads, stream_contracts
from project_io import REPORT, WORK, progress, save_json, sha

def native_stream_fixture(data, chunk_size):
    binary = (WORK / 'analysis/native/main.flat.bin').read_bytes()
    engine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    engine.mem_map(5304320, 8192)
    engine.mem_write(5304320, binary[5304320:5312512])
    obj, header, vector, chunk, stack, stop = (268435456, 285212672, 301989888, 318767104, 536870912, 1610612736)
    engine.mem_map(obj, 65536)
    nodes = asset_nodes(data)
    header_size = min((row['offset'] for row in nodes))
    engine.mem_map(header, (header_size + 4095) // 4096 * 4096)
    engine.mem_map(vector, (len(nodes) * 40 + 4095) // 4096 * 4096)
    engine.mem_map(chunk, (chunk_size + 4095) // 4096 * 4096)
    engine.mem_map(stack, 65536)
    engine.mem_map(stop, 4096)
    metadata = bytearray(data[:header_size])
    table = struct.unpack_from('<Q', metadata, 40)[0]
    struct.pack_into('<Q', metadata, 40, header + table)
    for index, row in enumerate(nodes):
        struct.pack_into('<Q', metadata, table + index * 8, header + row['node'])
        engine.mem_write(vector + index * 40, struct.pack('<5Q', 0, row['decoded'], header + row['node'], 0, 0))
    engine.mem_write(header, bytes(metadata))
    engine.mem_write(obj + 40112, struct.pack('<QQQQQ', header, 0, header_size, vector, vector + len(nodes) * 40))
    current_offset = header_size
    failure = []
    callbacks = []

    def consume(uc, address, size, user_data):
        if address != 5307344:
            return
        record = uc.reg_read(UC_ARM64_REG_X0)
        source = uc.reg_read(UC_ARM64_REG_X1)
        available = uc.reg_read(UC_ARM64_REG_X2)
        index = (record - vector) // 40
        row = nodes[index]
        consumed = struct.unpack('<Q', uc.mem_read(record + 32, 8))[0]
        actual = current_offset + source - chunk
        expected = row['offset'] + consumed
        if actual != expected:
            failure.append({'asset_index': index, 'asset': row['name'], 'chunk_file_offset': current_offset, 'supplied_file_offset': actual, 'required_file_offset': expected, 'wrong_header_hex': data[actual:actual + 8].hex(), 'correct_header_hex': data[expected:expected + 8].hex()})
            uc.emu_stop()
            return
        amount = min(available, row['compressed'] - consumed)
        consumed += amount
        uc.mem_write(record + 32, struct.pack('<Q', consumed))
        callbacks.append(index)
        uc.reg_write(UC_ARM64_REG_X0, int(consumed == row['compressed']))
        uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_X30))
    engine.hook_add(UC_HOOK_CODE, consume, begin=5307344, end=5307344)
    for current_offset in range(header_size, len(data), chunk_size):
        body = data[current_offset:current_offset + chunk_size]
        engine.mem_write(chunk, body)
        engine.reg_write(UC_ARM64_REG_X0, obj)
        engine.reg_write(UC_ARM64_REG_X1, chunk)
        engine.reg_write(UC_ARM64_REG_X2, len(body))
        engine.reg_write(UC_ARM64_REG_SP, stack + 32768)
        engine.reg_write(UC_ARM64_REG_X30, stop)
        engine.emu_start(5307056, stop, count=200000)
        if failure:
            break
        assert engine.reg_read(UC_ARM64_REG_PC) == stop, 'Instruction budget exceeded'
    complete = struct.unpack('<I', engine.mem_read(obj + 40120, 4))[0]
    if not failure:
        assert complete == len(nodes), (complete, len(nodes))
    return {'chunk_bytes': chunk_size, 'complete_members': complete, 'member_count': len(nodes), 'wrong_input_pointers': failure, 'callback_count': len(callbacks), 'native_instruction_range': ['0x50fab0', '0x50fbc8'], 'native_code_sha256': sha(binary[5307056:5307336]), 'scope': 'actual scalar ARM64 pointer-selection loop; member decompression consumption modeled; no game or GPU initialized', 'runtime_tested': False}

def native_wrong_input_fixture(wrong, correct):
    """Run the actual frame reader, streaming decoder and caller's retry loop."""
    binary = (WORK / 'analysis/native/main.flat.bin').read_bytes()
    engine = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    engine.mem_map(0, (len(binary) + 4095) // 4096 * 4096)
    engine.mem_write(0, binary)
    engine.mem_map(268435456, 65536)
    engine.mem_map(536870912, 65536)
    context, inp, outp, source, dest = (268435456, 268439552, 268439808, 268443648, 268447744)
    stop = 536932352

    def memcpy(uc, address, size, unused):
        d, s, n = (uc.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2))
        uc.mem_write(d, bytes(uc.mem_read(s, n)))
        uc.reg_write(UC_ARM64_REG_PC, uc.reg_read(UC_ARM64_REG_X30))
    engine.hook_add(UC_HOOK_CODE, memcpy, begin=8313104, end=8313104)
    header_results = []
    for label, body in (('actual_wrong_location', wrong), ('actual_correct_location', correct)):
        engine.mem_write(source, body)
        for register, value in ((UC_ARM64_REG_X0, dest), (UC_ARM64_REG_X1, source), (UC_ARM64_REG_X2, len(body)), (UC_ARM64_REG_X30, stop), (UC_ARM64_REG_SP, 536903680)):
            engine.reg_write(register, value)
        engine.emu_start(4015936, stop, count=10000)
        value = engine.reg_read(UC_ARM64_REG_X0)
        value -= 1 << 64 if value >> 63 else 0
        header_results.append({'input': label, 'native_header_result': value})
    assert [r['native_header_result'] for r in header_results] == [-2, 0]
    engine.mem_write(context, bytes(208))
    engine.mem_write(source, wrong)
    engine.mem_write(inp, struct.pack('<3Q', source, len(wrong), 0))
    engine.mem_write(outp, struct.pack('<3Q', dest, 1024, 0))
    decoder_results = []
    for _ in range(2):
        for register, value in ((UC_ARM64_REG_X0, context), (UC_ARM64_REG_X1, outp), (UC_ARM64_REG_X2, inp), (UC_ARM64_REG_X30, stop), (UC_ARM64_REG_SP, 536903680)):
            engine.reg_write(register, value)
        engine.emu_start(4029280, stop, count=10000)
        value = engine.reg_read(UC_ARM64_REG_X0)
        value -= 1 << 64 if value >> 63 else 0
        result = {'return': value, 'input_pos': struct.unpack('<Q', engine.mem_read(inp + 16, 8))[0], 'output_pos': struct.unpack('<Q', engine.mem_read(outp + 16, 8))[0]}
        assert result == {'return': -2, 'input_pos': 0, 'output_pos': 0}
        decoder_results.append(result)
    stack = 536903680
    engine.mem_write(268451840, struct.pack('<Q', context))
    engine.mem_write(stack, struct.pack('<6Q', dest, 1024, 0, source, len(wrong), 0))
    engine.reg_write(UC_ARM64_REG_X22, 268451840)
    engine.reg_write(UC_ARM64_REG_SP, stack)
    visits = []

    def count_decoder(uc, address, size, unused):
        visits.append(struct.unpack('<Q', uc.mem_read(stack + 40, 8))[0])
        if len(visits) == 4:
            uc.emu_stop()
    engine.hook_add(UC_HOOK_CODE, count_decoder, begin=4029280, end=4029280)
    engine.emu_start(5307612, 5307648, count=10000)
    assert visits == [0, 0, 0, 0]
    return {'native_frame_header_reader': '0x3d4740', 'header_controls': header_results, 'native_stream_decoder': '0x3d7b60', 'decoder_repeated_calls': decoder_results, 'native_caller_retry_loop': ['0x50fcdc', '0x50fcf4'], 'retry_loop_input_positions': visits, 'retry_loop_did_not_exit': True, 'only_memcpy_stubbed': True, 'runtime_tested': False}

def main():
    release = json.loads((WORK / 'analysis/bootfix_v011/release_final.json').read_text(encoding='utf-8'))
    assert sha(Path(release['path']).read_bytes()) == release['sha256']
    results, totals = ({}, {'retail_issues': 0, 'v011_issues': 0, 'corrected_issues': 0})
    with zipfile.ZipFile(release['path']) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
        for row in manifest['resources']:
            filename = row['path'].rsplit('/', 1)[1]
            root = 'original/dlc/romfs/Archive' if '/010068300E08F' in row['path'] else 'original/effective/romfs/Archive'
            original = (WORK / root / filename).read_bytes()
            old = archive.read(row['path'])
            a, b = (stream_contracts(original), stream_contracts(old))
            totals['retail_issues'] += len(a['issues'])
            totals['v011_issues'] += len(b['issues'])
            assert not a['issues']
            if not b['issues']:
                continue
            new = reorder_encoded_payloads(old)
            c = stream_contracts(new)
            totals['corrected_issues'] += len(c['issues'])
            fixtures = {}
            for chunk_size in (32768, 65536, 1048576):
                controls = {'retail': native_stream_fixture(original, chunk_size), 'v011': native_stream_fixture(old, chunk_size), 'corrected': native_stream_fixture(new, chunk_size)}
                whole_payload_fits_chunk = len(old) - min((n['offset'] for n in asset_nodes(old))) <= chunk_size
                assert controls['v011']['wrong_input_pointers'] or whole_payload_fits_chunk
                if whole_payload_fits_chunk:
                    assert not controls['v011']['wrong_input_pointers']
                assert not controls['retail']['wrong_input_pointers']
                assert not controls['corrected']['wrong_input_pointers']
                fixtures[str(chunk_size)] = controls
            wrong = fixtures['65536']['v011']['wrong_input_pointers'][0]
            decoder = native_wrong_input_fixture(bytes.fromhex(wrong['wrong_header_hex']), bytes.fromhex(wrong['correct_header_hex']))
            results[filename] = {'ordering_violations': b['issues'], 'fixtures': fixtures, 'actual_native_decoder_failure': decoder, 'all_encoded_member_bytes_equal': True}
    assert totals == {'retail_issues': 0, 'v011_issues': 41, 'corrected_issues': 0}
    assert len(results) == 2
    evidence = {'totals': totals, 'affected_archives': results, 'runtime_tested': False}
    save_json(WORK / 'analysis/bootfix_v012/native_stream_controls.json', evidence)
    save_json(REPORT / '黑屏排查/v0.1.2原生流式读取正负对照.json', evidence)
    progress(_ptp_config.value('text_data_b324c32993'))
    progress(_ptp_config.value('text_data_fb1cc58fb9'))
    print(json.dumps({'totals': totals, 'affected_archives': list(results), 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
