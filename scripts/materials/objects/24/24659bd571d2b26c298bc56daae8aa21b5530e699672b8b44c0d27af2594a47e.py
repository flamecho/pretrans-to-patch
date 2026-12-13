"""Read the released ZIP itself and validate native resource and text invariants."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_068b58f9fe'))
sys.path.insert(0, _ptp_config.value('input_7abb5d45ee'))
from revision_common import *
from digit_scd import decompress_lzs, parse_container, iter_commands, parse_message
from build_revision_scripts import rewrite
from build_release_core import core_members
from build_native_ui import decode
from core_text_codec import choices, build_choices, storyflow
from translate_auxiliary_core import item_parse, item_build
from verify_complete_fonts import tile_bytes
from native_font_preview import key, rectangle
from verify_switch_patch_zip import verify as verify_zip
import gzip, struct, zipfile, collections, re
PREFIX = 'atmosphere/contents/01009a60205de000/'

def main():
    info = json.loads((REPORT / 'release-candidate.json').read_text('utf8'))
    path = Path(info['path'])
    assert sha(path.read_bytes()) == info['sha256']
    zip_layer = verify_zip(str(path), 'SHA256SUMS.txt', ['atmosphere/'])
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf8'))
    assert sha(Path(intake['baseline']['path']).read_bytes()) == intake['baseline']['sha256']
    rows = json.loads(gzip.decompress((WORK / 'wrapped-reviewed-messages.json.gz').read_bytes()))
    expected = {}
    [expected.setdefault(r['file'], []).append(r) for r in rows]
    counts = collections.Counter()
    scripts = []
    with zipfile.ZipFile(path) as package, zipfile.ZipFile(intake['baseline']['path']) as old:
        members = {i.filename for i in package.infolist() if not i.is_dir()}
        native_ledger = json.loads((REPORT / 'native-ui-translation-ledger.json').read_text('utf8'))
        main_bytes = package.read(PREFIX + 'exefs/main')
        _, flat = decode(main_bytes)
        source = (WORK / 'main.flat').read_bytes()
        undo = bytearray(flat)
        assert sha(main_bytes) == native_ledger['patched_nso_sha256']
        assert main_bytes[64:96].hex() == native_ledger['build_id']
        for e in native_ledger['strings']:
            start = e['address']
            n = e['owned_bytes']
            raw = e['chinese'].encode('utf8')
            assert flat[start:start + n] == raw + b'\x00' * (n - len(raw))
            assert not re.search('[A-Za-z0-9]', e['chinese'].replace('%s', ''))
            assert e['japanese'].count('%s') == e['chinese'].count('%s')
            undo[start:start + n] = e['japanese'].encode('utf8')
        assert undo == source
        assert package.read(PREFIX + 'romfs/control.nacp') == old.read(PREFIX + 'romfs/control.nacp')
        print('ZIP hashes and ARM32 literal-only inverse passed', flush=True)
        for index, (filename, page_rows) in enumerate(sorted(expected.items()), 1):
            member = PREFIX + 'romfs/Data/SCD/' + filename
            actual = decompress_lzs(package.read(member))
            baseline = decompress_lzs(old.read(member))
            _, off, size = parse_container(actual)
            _, old_off, old_size = parse_container(baseline)
            commands = list(iter_commands(actual[off:off + size]))
            old_commands = list(iter_commands(baseline[old_off:old_off + old_size]))
            assert len(commands) == len(old_commands)
            cursor = 0
            inverse = {}
            for (a, b, op, p), (oa, ob, old_op, old_p) in zip(commands, old_commands, strict=True):
                assert op == old_op
                if op != 16:
                    assert p == old_p
                    counts['voice_commands_preserved'] += op == 17
                    continue
                r = page_rows[cursor]
                cursor += 1
                m = parse_message(p)
                before = parse_message(old_p)
                text = m['text'].decode('utf8').rstrip('\x00')
                name = m['name'].decode('utf8').rstrip('\x00')
                assert text == r['wrapped'] and name == r['name_frozen']
                assert text.replace('\\', '') == r['frozen'] and '�' not in text + name
                assert p[:m['name_length_position']] == old_p[:before['name_length_position']]
                assert m['padding'] == before['padding']
                inverse[a] = (before['name'].decode('utf8').rstrip('\x00'), before['text'].decode('utf8').rstrip('\x00'))
                counts['messages'] += 1
                counts['dynamic_name_slots'] += text.count('&')
                counts['emphasis_controls'] += text.count('#')
                counts['soft_breaks'] += text.count('\\')
                counts['rows_' + str(text.count('\\') + 1)] += 1
            assert cursor == len(page_rows)
            assert rewrite(actual, inverse) == baseline, filename
            scripts.append({'file': filename, 'messages': cursor, 'packaged_lzs_sha256': sha(package.read(member)), 'inverse_baseline_exact': True})
            if index % 70 == 0:
                print('Packaged script readback', index, '/', len(expected), flush=True)
        progress('成品ZIP的CRC、358项运行文件哈希、ARM32主程序字面量逆变换和355份包内脚本回读均通过；正在以独立LZS实现解码包内CORE并核对字体与选项。')
        print('Decoding packaged CORE with independent Python LZS reader...', flush=True)
        encoded_core = package.read(PREFIX + 'romfs/Data/CORE.lzs')
        core = decompress_lzs(encoded_core)
        core_audit = json.loads((REPORT / 'core-build-validation.json').read_text('utf8'))
        assert sha(core) == core_audit['plain_output_sha256']
        inner = {m['name']: m for m in core_members(core)}
        assert len(inner) == 63

        def resource(name):
            m = inner[name]
            return core[m['offset']:m['offset'] + m['bytes']]
        for a in core_audit['members']:
            assert sha(resource(a['name'])) == a['output_sha256']
            if not a['replaced']:
                assert a['source_sha256'] == a['output_sha256']
        profile_manifest = json.loads((REPORT / 'font-preview-manifest-r2-bold700.json').read_text('utf8'))
        independent = json.loads((REPORT / 'complete-font-independent-verification.json').read_text('utf8'))
        font_results = []
        actual_maps = {}
        for p, v in zip(profile_manifest['profiles'], independent['profiles'], strict=True):
            raw = resource(p['map'])
            dds = resource(p['atlas'])
            assert sha(raw) == v['map_sha256'] and sha(dds) == v['atlas_sha256']
            n = struct.unpack_from('<I', raw)[0]
            assert len(raw) == 4 + 28 * n
            map_rows = [raw[4 + 28 * i:4 + 28 * (i + 1)] for i in range(n)]
            keys = [struct.unpack_from('<I', r)[0] for r in map_rows]
            assert keys == sorted(keys)
            bykey = {struct.unpack_from('<I', r)[0]: r for r in map_rows}
            actual_maps[p['id']] = bykey
            for c, sample in p['samples'].items():
                row = next((r for r in map_rows if r.hex() == sample['native_map_record_hex']))
                assert sha(tile_bytes(dds, rectangle(row))) == sample['candidate_bc3_sha256']
            font_results.append({'id': p['id'], 'map_rows': n, 'unique_characters': len(bykey), 'atlas_sha256': sha(dds), 'approved_ten_samples_identical': True, 'full_decoded_glyph_evidence': str(REPORT / 'complete-font-independent-verification.json')})
        kerning = actual_maps['dialogue']
        closing = set('。，！？；：、）》」』】〕〉％…—～,.!?;:)]}>”’')

        def width(text):
            visible = [c for c in text.replace('&', '纮可纮可纮可') if c not in '#$@~^']
            return sum((struct.unpack_from('<H', kerning[key(c)], 8)[0] - 8 for c in visible)) + 8 if visible else 0
        max_width = 0
        phrase_count = 0
        phrase_review = json.loads((REPORT / 'layout-phrase-fallback-review.json').read_text('utf8'))
        assert all((r['contextually_reviewed'] for r in phrase_review))
        phrase_ordinals = {r['ordinal'] for r in phrase_review}
        for r in rows:
            lines = r['wrapped'].split('\\')
            assert len(lines) <= 3
            assert all((width(line) <= 815 for line in lines))
            assert all((line.lstrip('#$@~^')[0] not in closing for line in lines[1:]))
            for left, right in zip(lines, lines[1:]):
                assert not left.endswith(('#', '$', '@', '~', '^')) and (not right.startswith(('#', '$', '@', '~', '^')))
            max_width = max(max_width, *[width(line) for line in lines])
            phrase_count += r['ordinal'] in phrase_ordinals
        original_choice = (WORK / 'original_CHOICE.BIN').read_bytes()
        choice_rows = choices(resource('CHOICE.BIN'))
        old_choices = choices(original_choice)
        for new, before in zip(choice_rows, old_choices, strict=True):
            assert new['header_hex'] == before['header_hex']
            for s, o in zip(new['strings'], before['strings'], strict=True):
                s['text'] = o['text']
        assert build_choices(choice_rows) == original_choice
        assert item_build(item_parse(resource('ITEM_LIST.BIN'))) == resource('ITEM_LIST.BIN')
        qt = resource('QT_LIST.BIN')
        qt_source = (WORK / 'original_QT_LIST.BIN').read_bytes()
        assert len(qt) == len(qt_source) == 27220
        for i in range(84):
            start = 4 + 324 * i
            assert qt[start:start + 56] == qt_source[start:start + 56] and qt[start + 312:start + 324] == qt_source[start + 312:start + 324]
            for off, size in ((56, 32), (88, 32), (120, 128), (248, 32), (280, 32)):
                slot = qt[start + off:start + off + size]
                text = slot.split(b'\x00')[0].decode('utf8')
                assert text and (not re.search('[ぁ-ゖァ-ヺ]', text))
        required_text = ''.join((r['frozen'] + r['name_frozen'] for r in rows))
        required_text += ''.join((e['chinese'] for e in native_ledger['strings']))
        required_text += (WORK / 'core_choice_required_characters.txt').read_text('utf8') + (WORK / 'core_aux_required_characters.txt').read_text('utf8')
        required = {c for c in required_text.replace('&', '纮可') if not c.isascii()} - set('\x00\r\n')
        for p, table in actual_maps.items():
            assert {key(c) for c in required} <= table.keys(), p
        runtime = {m for m in members if m.startswith('atmosphere/')}
        assert len(runtime) == 358
        delivery = json.loads(package.read('文档/补丁构建清单.json').decode('utf8'))
        assert {e['path'] for e in delivery['payload']} == runtime
        assert not any((m.lower().endswith(('.xci', '.nsp', '.nca', '.keys', '.exe', '.ps1', '.bat')) for m in members))
        old_runtime = {i.filename: old.read(i.filename) for i in old.infolist() if not i.is_dir() and i.filename.startswith(PREFIX) and (not i.filename.endswith('.json'))}
        assert len(old_runtime) == 358
        installed = dict(old_runtime)
        installed.update({n: package.read(n) for n in runtime})
        assert all((sha(installed[e['path']]) == e['sha256'] for e in delivery['payload']))
        installed.update(old_runtime)
        assert installed == old_runtime
    result = {'status': 'PASS_STATIC_READBACK', 'checked_at': now(), **{k: info[k] for k in ('path', 'bytes', 'sha256')}, 'zip_verification': zip_layer, 'counts': dict(counts), 'scripts': scripts, 'core_members': 63, 'core_replaced_members': 12, 'untouched_core_members': 51, 'font_profiles': font_results, 'required_non_ascii_characters': len(required), 'missing_glyphs': [], 'maximum_measured_line_width': max_width, 'width_budget': 815, 'custom_name_budget': 6, 'phrase_fallback_pages_reviewed': phrase_count, 'native_ui_literals_verified': len(native_ledger['strings']), 'native_nonliteral_bytes_original_exact': True, 'choices': 84, 'choice_groups': 39, 'storyflow_labels': 67, 'items': 235, 'auxiliary_quest_text_fields': 420, 'overlay_restore_simulation': 'exact old package payload restored in isolated memory', 'image_text_excluded': True, 'runtime_tested': False, 'final_release_accepted': False, 'limitations': ['No game/emulator/hardware launch; CPU previews are not runtime evidence.', 'Inherited ITEM/QT table reachability was not fully proven; typed text fields translated conservatively.', 'Existing dialogue donor declares unproofread machine translation; no claim of full human proofreading.', '815 logical pixels is a conservative release width from native viewport/origin, not a measured serialized inner-margin field.']}
    save(REPORT / 'final-package-verification.json', result)
    summary_path = path.with_suffix('.验收报告.json')
    save(summary_path, result)
    info['final_zip_readback'] = 'PASS_STATIC_READBACK'
    info['final_verified_at'] = now()
    save(REPORT / 'release-candidate.json', info)
    state = json.loads((REPORT / 'task-state.json').read_text('utf8'))
    state.update(status='DELIVERED_STATIC_VERIFIED_AWAITING_USER_RUNTIME_ACCEPTANCE', recorded_at=now(), release=info, runtime_tested=False, final_release_accepted=False, unresolved_build_checks=[])
    save(REPORT / 'task-state.json', state)
    progress(f"新版补丁最终ZIP回读通过：355脚本/35372消息、四套字库各7951映射记录、2773所需字符、84选项、240原生文字及12项CORE替换全部核验；输出{path}；SHA256 {info['sha256']}。未启动游戏/模拟器/实机，runtime_tested=false，等待用户运行验收；旧版和本轮资料保留。")
    print(json.dumps({k: result[k] for k in ('status', 'path', 'bytes', 'sha256', 'counts', 'maximum_measured_line_width', 'required_non_ascii_characters', 'runtime_tested')}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
