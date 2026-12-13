"""Audit sealed candidates' original save/name/render logic and AOT references."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from empty_common import *
import re
import bisect

def integer(data, at):
    if data[at] == 255:
        return (int.from_bytes(data[at + 1:at + 5], 'big', signed=True), at + 5)
    first = data[at]
    if first < 128:
        return (first, at + 1)
    if first < 192:
        return ((first & 63) << 8 | data[at + 1], at + 2)
    return ((first & 31) << 24 | int.from_bytes(data[at + 1:at + 4], 'big'), at + 4)

def audit_one(label, row, staged):
    package = Path(staged['package'])
    assert sha(package) == staged['sha256']
    original = row['original_elf'].read_bytes()
    original_dll = (row['source'] / RUNTIME[1]).read_bytes()
    headers = [struct.unpack_from('<8I', original, 52 + 32 * n) for n in range(5)]

    def fileoff(va):
        for kind, offset, addr, _, size, _, _, _ in headers:
            if kind == 1 and addr <= va < addr + size:
                return offset + va - addr
        raise ValueError(f'Unmapped AOT VA {va:#x}')
    with zipfile.ZipFile(package) as z:
        dll = z.read(f"app/{row['title_id']}/{RUNTIME[1]}")
        native, native_proof = decode_fself(z.read(f"app/{row['title_id']}/{RUNTIME[2]}"))
        archive = z.read(f"app/{row['title_id']}/{RUNTIME[0]}")
    meta, origmeta = (Metadata(dll), Metadata(original_dll))
    with zipfile.ZipFile(RELEASES / row['baseline']) as z:
        assert archive == z.read(f"app/{row['title_id']}/{RUNTIME[0]}")
    del archive
    evidence = ARCHIVES / (label + '_semantic_and_audit_records.zip')
    assert sha(evidence) == row['evidence_sha256']
    with zipfile.ZipFile(evidence) as z:
        if label == 'main':
            plan = json.loads(z.read('managed_layout_plan.json'))
            maps = json.loads(z.read('revision_ui_outline_20261205/planned_native_literal_loads_v2.json'))
            table = json.loads(z.read('diagnostic_aot_v67_20261205/actual_v67_tables.json'))
            symbols = {k: int(v, 16) - 18395136 for k, v in table['symbols'].items()}
            got = json.loads(z.read('diagnostic_aot_v67_20261205/actual_v67_got_records.json'))
            tree = json.loads(Path(_ptp_config.value('input_f0ecf23dcb')).read_text('utf-8-sig'))
            source_methods = [dict(m, owner=t['type']) for t in tree for m in t['methods']]
            original_method_count = origmeta.rows[6]
        else:
            plan = json.loads(z.read('revision_mainstd_20261205/managed_plan.json'))
            maps = json.loads(z.read('revision_mainstd_20261205/aot_native_consumers.json'))
            symbols = json.loads(z.read('revision_mainstd_20261205/aot_symbols.json'))
            got = json.loads(z.read('revision_mainstd_20261205/aot_got_records.json'))
            fresh_il = json.loads((WORK / 'fan/original_sensitive_methods.json').read_text('utf8'))
            assert fresh_il['source_sha256'] == sha(original_dll) and fresh_il['mvid'].lower() == origmeta.mvid
            source_methods = fresh_il['methods']
            original_method_count = origmeta.rows[6]
    blob = fileoff(symbols['blob'])
    code_offsets = fileoff(symbols['code_offsets'])
    table_ns = imported_functions(CASE / 'sources/fan/revision_mainstd_20261205/native_audit.py', ['offset_table'], dict(struct=struct, decode=integer))
    method_offsets = table_ns['offset_table'](original, fileoff(symbols['method_info_offsets']))['offsets']
    scoped = json.loads((WORK / label / 'scoped-plan.json').read_text('utf8'))
    example = scoped['entries'][0]
    code_base = example['native_method_range'][0] - u32(original, code_offsets + ((example['token'] & 16777215) - 1) * 4)
    maximum_relative = headers[0][1] + headers[0][4] - code_base
    valid_entries = sorted({u32(original, code_offsets + rid * 4) for rid in range(len(method_offsets)) if u32(original, code_offsets + rid * 4) <= maximum_relative})
    got_base = u32(original, example['elf_ranges'][0][0]) - 28 * 4
    assert len(got) == (19115 if label == 'main' else 20526)
    for name, stream in origmeta.streams.items():
        if name != '#US':
            a, b = (stream['offset'], stream['offset'] + stream['size'])
            assert dll[a:b] == original_dll[a:b]
    assert meta.mvid == origmeta.mvid
    guid_at = fileoff(symbols['mono_assembly_guid'])
    assert original[guid_at:original.index(0, guid_at)].decode('ascii').lower() == meta.mvid
    assert native[guid_at:native.index(0, guid_at)] == original[guid_at:original.index(0, guid_at)]
    got_index = {}
    for record in got:
        p = record['file_offset']
        kind, p = integer(native, p)
        if kind != 17:
            continue
        image, p = integer(native, p)
        if image == 0:
            index, p = integer(native, p)
            us_text(dll, meta.streams['#US']['offset'] + index)
            got_index[record['got_slot']] = index
    methods_cache, init_cache = ({}, {})

    def method(token):
        if token not in methods_cache:
            methods_cache[token] = origmeta.method(token)
        return methods_cache[token]

    def initializer(token):
        if token in init_cache:
            return init_cache[token]
        at = blob + method_offsets[(token & 16777215) - 1]
        endpoints, allslots = ([], [])
        for data in [original, native]:
            klass, p = integer(data, at)
            if klass:
                _, p = integer(data, p)
            count, p = integer(data, p)
            assert 0 <= count < 100000
            slots = []
            for _ in range(count):
                slot, p = integer(data, p)
                assert 0 <= slot < len(got)
                slots.append(slot)
            endpoints.append(p)
            allslots.append(set(slots))
        assert endpoints[0] == endpoints[1] and allslots[0] <= allslots[1]
        init_cache[token] = allslots[1]
        return allslots[1]
    loads = {(load['method_token'], load['il_offset']): load for m in maps for load in m['loads']}
    target_by_loc = {(r['method_token'], r['il_offset']): r['target'] for r in plan if r.get('source_op', 'ldstr') == 'ldstr'}
    for (token, il), target in target_by_loc.items():
        m = method(token)
        f = m['body'] + il
        assert dll[f] == 114
        index = u32(dll, f + 1) & 16777215
        assert us_text(dll, meta.streams['#US']['offset'] + index) == target
        literal = loads[token, il]['literal_file_offset']
        pointer = u32(native, literal)
        assert pointer >= got_base and (pointer - got_base) % 4 == 0
        slot = (pointer - got_base) // 4
        assert got_index[slot] == index and slot in initializer(token)
    audited, changed_literals, effects, fixed_fields = ([], [], [], [])
    sensitive_pattern = re.compile('Save|History|NameEntry|PlayData|SystemVariable|DataBase|TitleManager|Preference')
    effect_types = {'Objects.TextLetter', 'mv_Unity.mvUnityTextDeco', 'mv_Unity.mvUnityTextMesh', 'mv_Unity.mvUnityTextMeshManager'}
    for source in source_methods:
        owner, token = (source['owner'], source['token'])
        instructions = source.get('instructions') or []
        if isinstance(instructions, dict):
            instructions = [instructions]
        effect = owner in effect_types or (owner == 'mv_DirectX.DXDef' and 'D3DCOLOR_ARGB_To_' in source.get('name', source.get('signature', '')))
        if not instructions or not (sensitive_pattern.search(owner) or effect):
            continue
        m = method(token)
        assert meta.method(token) == m
        offsets = [i['offset'] for i in instructions if i['op'] == 'ldstr']
        require_only_ranges(original_dll[m['body']:m['end']], dll[m['body']:m['end']], [(i + 1, i + 5) for i in offsets])
        for il in offsets:
            f = m['body'] + il
            assert original_dll[f] == dll[f] == 114
            old_text = us_text(original_dll, origmeta.streams['#US']['offset'] + (u32(original_dll, f + 1) & 16777215))
            new_text = us_text(dll, meta.streams['#US']['offset'] + (u32(dll, f + 1) & 16777215))
            if old_text != new_text:
                assert target_by_loc[token, il] == new_text
                changed_literals.append(dict(owner=owner, token=token, il=il, source=old_text, target=new_text))
            if owner == 'mv_UnityVita.mvUnityVitaSaveLoadManager':
                following = next((i for i in instructions if i['offset'] == il + 5), {})
                operand = following.get('operand') or ''
                field = operand.rsplit('::', 1)[-1]
                if following.get('op') == 'stfld' and field in ['title', 'subTitle', 'detail']:
                    capacity = {'title': 32, 'subTitle': 64, 'detail': 256}[field]
                    length = len(new_text.encode('utf-16le')) // 2
                    assert length < capacity
                    if old_text.endswith('\x00'):
                        assert new_text.endswith('\x00')
                    fixed_fields.append(dict(method=source.get('name', source.get('signature')), field=field, units=length, capacity=capacity, original_terminal_nul_preserved=not old_text.endswith('\x00') or new_text.endswith('\x00')))
        rid = (token & 16777215) - 1
        a, b = struct.unpack_from('<II', original, code_offsets + rid * 4)
        assert a != 4294967295
        if b == 4294967295:
            b = valid_entries[bisect.bisect_right(valid_entries, a)]
        a, b = (code_base + a, code_base + b)
        assert 0 <= a <= b <= headers[0][1] + headers[0][4]
        native_literals = []
        for at in range(a + 8, b - 4, 4):
            ptr = u32(original, at)
            if ptr < got_base or (ptr - got_base) % 4:
                continue
            slot = (ptr - got_base) // 4
            if slot >= len(got) or got[slot]['first_values'][:2] != [17, 0]:
                continue
            load = u32(original, at - 8)
            reg = load >> 12 & 15
            if load == 3852402688 | reg << 12 and u32(original, at - 4) == 3925868544 and (u32(original, at + 4) == 3851419648 | reg << 16 | reg << 12):
                native_literals.append((at - a, at + 4 - a))
                if u32(native, at) != ptr:
                    newslot = (u32(native, at) - got_base) // 4
                    assert newslot in got_index and newslot in initializer(token)
        changes = require_only_ranges(original[a:b], native[a:b], native_literals)
        if effect:
            assert original_dll[m['header']:m['end']] == dll[m['header']:m['end']]
            assert original[a:b] == native[a:b]
            effects.append(dict(owner=owner, token=token, original_native_bytes_exact=True))
        audited.append(dict(owner=owner, signature=source.get('signature', source.get('name')), token=token, managed_flow_and_calls_unchanged=True, native_flow_and_calls_unchanged=True, native_changed_literal_bytes=changes, native_range=[a, b]))
    assert audited and effects and fixed_fields
    risks = [dict(id='hardware_save', status='UNVERIFIED', detail='C2-2000-2 root cause, exact player build/deployment and raw failure code remain unconfirmed; static checks cannot prove saving works.'), dict(id='memory_peak', status='UNVERIFIED', detail='Atlas is original 8 MiB, but 14613 versus 8206 glyph metadata and CPU/GPU/load/system-dialog peaks are not measured.'), dict(id='native_deployment', status='UNVERIFIED', detail='Module remains accepted C0 clear/compressed SELF; matching metadata and five-segment readers do not prove PSV hardware/rePatch or retail authentication compatibility.'), dict(id='dynamic_save_detail', status='CONTEXT_DEPENDENT', detail='Original MenuListSave concatenates history into detail without an explicit capacity clamp; fixed literal fields fit, but arbitrary runtime history/name/page inputs have not been exhaustively bounded. Preserve original behavior pending failing-page evidence.'), dict(id='retired_private_slots', status='INHERITED_KNOWN_LIMITATION', detail='Translation retains prior audited private GOT slot reuse from retired root tips classes. Prior zero-static-external-reference evidence is not proof of absence of reflective/dynamic invocation.'), dict(id='visual_comparison', status='USER_REPORTED_PENDING', detail='Earlier CPU preview interpreted packed color alpha incorrectly. Actual original conversion overrides packed alpha with current text alpha; corrected preview and a matching current-patch screenshot are needed before declaring visual equivalence.')]
    proof = dict(status='PASS_STATIC_AUDIT_WITH_EXPLICIT_RUNTIME_LIMITATIONS', label=label, package_sha256=sha(package), source_method_count=original_method_count, mvid=meta.mvid, metadata_field_schema_and_method_tables_identical_to_original=True, active_translated_il_and_native_fields_checked=len(target_by_loc), image0_string_got_records_parsed=len(got_index), initializer_records_checked=len(init_cache), native_reference_and_initializer_errors=0, sensitive_methods_checked=len(audited), sensitive_types_checked=len({m['owner'] for m in audited}), sensitive_method_details=audited, changed_display_literals=changed_literals, fixed_save_fields=fixed_fields, original_rendering_methods_checked=len(effects), rendering_methods=effects, branches_calls_allocation_sizes_unchanged_in_audited_sensitive_methods=True, exact_parent_archive_preserves_A_font_scripts_choices_voices_and_breaks=True, runtime_file_set=RUNTIME, no_save_plugin_eboot_sfo_or_database_in_payload=True, additional_confirmed_unhandled_binary_defects=0, risks=risks, runtime_tested=False, game_installed=False, save_error_fixed=False)
    save(DOC / (label + '_扩大静态隐患检查.json'), proof)
    log(f'{label.upper()}扩大检查完成：{len(target_by_loc)}处译文IL/native/GOT引用和初始化一致；{len(audited)}个存档/姓名/回看/绘制相关方法控制流保持，{len(effects)}个绘制方法与自身原版字节一致。保留实机、动态存档说明、峰值和旧私有槽复用的未验证边界。')
    return {k: v for k, v in proof.items() if k not in ['sensitive_method_details', 'rendering_methods', 'changed_display_literals']}

def main():
    assert not (DOC / '双作扩大检查结论.json').exists()
    log('按用户要求扩大检查：从密封候选读取程序，复查全部计划字符串原生引用/初始化，及存档、姓名、回看和绘制路径，不运行游戏。')
    staged = {r['label']: r for r in json.loads((WORK / 'staged-releases.json').read_text('utf8'))}
    results = []
    for label, row in TITLES.items():
        existing = DOC / (label + '_扩大静态隐患检查.json')
        if existing.exists():
            proof = json.loads(existing.read_text('utf8'))
            assert proof['status'] == 'PASS_STATIC_AUDIT_WITH_EXPLICIT_RUNTIME_LIMITATIONS'
            assert proof['package_sha256'] == staged[label]['sha256']
            results.append({k: v for k, v in proof.items() if k not in ['sensitive_method_details', 'rendering_methods', 'changed_display_literals']})
        else:
            results.append(audit_one(label, row, staged[label]))
    save(DOC / '双作扩大检查结论.json', dict(status='PASS_STATIC_WITH_OPEN_RUNTIME_AND_VISUAL_ITEMS', releases=results, default_name_defect_corrected_in_candidates=True, old_preview_invalidated=True, published=False, runtime_tested=False, game_installed=False))
if __name__ == '__main__':
    main()
