"""Bounded native/PSP visible supplement. Writes only independent audit JSONs.

No EBOOT, script, config, font, scenario, ISO, or progress writes occur here.
Raw Squirrel operands and exact ELF instructions support classifications.
"""
from __future__ import annotations
import _ptp_source_config_764740c6c9 as _ptp_config
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
sys.path.insert(0, str(AUDIT / 'local_native_analysis'))
sys.path.insert(0, _ptp_config.value('input_8f4386b685'))
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_LITTLE_ENDIAN, CS_MODE_MIPS32
import sqparse
from build_keyboard_label_raw_20261204 import RawArrayStringPSB
ELF = WORK / 'source/PSP_GAME/SYSDIR/EBOOT.BIN.dec'
BASE = 142618624
EXPECTED_ELF_SHA = 'd5d7a8aa09a19b6866532397a825bba0190b42ecbca4632f19a54a3baad7aa55'
PROPOSAL = AUDIT / 'native_psp_visible_supplemental_proposals_20261204.json'
FATAL_PROPOSAL = AUDIT / 'native_umd_fatal_translation_proposal_20261204.json'
REPORT = AUDIT / 'native_system_coverage_readonly_20261204.json'
KEYBOARD_PROPOSAL = AUDIT / 'native_name_keyboard_label_supplemental_20261204.json'

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def parse(path):
    data = Path(path).read_bytes()
    assert data[:10] == b'\xfa\xfaRIQS\x01\x00\x00\x00'
    reader = sqparse.Reader(data, 10)
    f = sqparse.parse_func(reader)
    reader.tag(b'LIAT')
    assert reader.p == len(data)
    return f

def main():
    source_override = WORK / 'plain/script_psb/override.psb'
    prod_override = WORK / 'production_script_archive_20261204_r1/readback/script/override.nut.m'
    save_script = WORK / 'plain/script_psb/savesystem.psb'
    name_script = WORK / 'plain/script_psb/namedialog.psb'
    name_raw = WORK / 'plain/config_psb/name.psb'
    name_prod = WORK / 'production_config_archive_20261204_r1/readback/config/name.psb.m'
    corpus_path = AUDIT / 'production_font_corpus_20261204_r3.json'
    title_validation = WORK / 'production_title_metadata_20261204_r1/metadata_validation.json'
    script_proposals_path = AUDIT / 'script_visible_translation_proposals_20261204.json'
    system_proposals_path = AUDIT / 'system_prompt_translation_proposals.json'
    keyboard_receipt_path = WORK / 'production_keyboard_label_20261204_r1/keyboard_label_validation.json'
    watched = [ELF, source_override, prod_override, save_script, name_script, name_raw, name_prod, corpus_path, title_validation, script_proposals_path, system_proposals_path, keyboard_receipt_path]
    before = {str(p): sha(p) for p in watched}
    assert before[str(ELF)] == EXPECTED_ELF_SHA
    data = ELF.read_bytes()
    source = parse(source_override)
    prod = parse(prod_override)
    f = source.funcs[52]
    pf = prod.funcs[52]
    assert f.name == ('str', 'constructor') and f.instr == pf.instr
    corpus = set(read(corpus_path)['required_characters'])
    title = read(title_validation)['target_title']
    assert title == '雅恋 ～MIYAKO～ 淡雪之宴'

    def raw_script(which, index, start, stop):
        root = parse(which)
        func = root if index is None else root.funcs[index]
        result = []
        for i in range(start, min(stop, len(func.instr))):
            op, a1, a0, a2, a3 = func.instr[i]
            row = {'instruction': i, 'byte_offset': func.instr_pos + i * 8, 'opcode': f'0x{op:02x}', 'a1': a1, 'a0': a0, 'a2': a2, 'a3': a3}
            if op in (1, 8, 9) and 0 <= a1 < len(func.literals):
                row['literal'] = list(func.literals[a1])
            if op == 4:
                row['literal_pair'] = [list(func.literals[z]) if z != 7 or index != 52 else ['opaque', 'secureFileId omitted'] for z in (a1, a3)]
            result.append(row)
        return {'path': str(which), 'function': 'main' if index is None else f'main/{index}:{func.name[1]}', 'instructions': result}

    def disasm(start, stop):
        md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
        return [{'va': f'0x{i.address:08x}', 'offset': i.address - BASE, 'word': f"{struct.unpack('<I', i.bytes)[0]:08x}", 'decode': f'{i.mnemonic} {i.op_str}'} for i in md.disasm(data[start - BASE:stop - BASE], start)]
    targets = {22: ('gameTitle_and_BackupManager_title', title, "PSP path: MySaveSystem passes literal22 as SaveSystem.constructor's title argument (instruction47), which assigns manager.title at SaveSystem.constructor instructions80-82. The same literal22 enters info.gameTitle at instruction28; PSP branch assigns installer.title from it at SaveSystem.constructor instructions102-108."), 24: ('PSP_InstallManager_comment', '安装数据', 'info.installComment is created at MySaveSystem.constructor instruction30; PSP-only branch assigns installer.comment from it at SaveSystem.constructor instructions109-115.'), 26: ('PSP_InstallManager_detail', title + '的安装数据。', 'info.installDetail is created at MySaveSystem.constructor instruction32; PSP-only branch assigns installer.detail from it at SaveSystem.constructor instructions116-122.'), 39: ('systemDialogName_dollarS_expansion', '系统记录', 'MySaveSystem.constructor instruction56-57 unconditionally sets systemDialogName; SaveSystem.getSystemText instructions20-27 substitutes it for$S when systemBackup is active, then translated config/text strings reach system dialogs.'), 41: ('gameDialogName_dollarS_expansion', '存档', 'MySaveSystem.constructor instruction58-59 unconditionally sets gameDialogName; SaveSystem.getSystemText instructions11-18 substitutes it for$S when gameBackup is active, then translated config/text strings reach system dialogs.')}
    items = []
    for index, (surface, target, consumer) in targets.items():
        obj = f.literals[index]
        assert obj[0] == 'str' and pf.literals[index] == obj
        missing = sorted(set(target.replace('\n', '')) - corpus)
        assert not missing
        refs = []
        for i, (op, a1, a0, a2, a3) in enumerate(f.instr):
            if op in (1, 8, 9) and a1 == index or (op == 4 and index in (a1, a3)):
                refs.append(i)
        items.append({'location': f'script/override.psb:main/52:constructor.literal[{index}]', 'file': 'override.psb', 'function_path': 'main/52:constructor', 'literal_index': index, 'source': obj[1], 'target': target, 'surface': surface, 'consumer_evidence': consumer, 'literal_references_in_function': refs, 'production_r1_still_source': True, 'target_utf8_bytes': len(target.encode('utf-8')), 'missing_in_corpus_r3': missing, 'provenance': '当前模型按已确认原生/脚本消费者补译；标题沿用已批准SFO目标；未调用外部翻译API。'})
    proposal = {'date': '2026-12-04', 'status': 'CONFIRMED_PSP_VISIBLE_SUPPLEMENT_NOT_APPLIED', 'source_script_sha256': sha(source_override), 'production_r1_script_sha256': sha(prod_override), 'corpus_r3': str(corpus_path), 'corpus_r3_sha256': sha(corpus_path), 'count': len(items), 'new_required_characters': [], 'runtime_tested': False, 'instructions_or_other_literals_must_change': False, 'items': items}
    PROPOSAL.write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    fatal_offset = 1544720
    fatal_end = data.index(0, fatal_offset)
    fatal_source = data[fatal_offset:fatal_end].decode('utf-8')
    fatal_target = '文件已损坏，\n无法继续游戏。\n请按HOME键退出游戏。'
    assert fatal_source == 'ファイルが壊れているため、\nこれ以上ゲームを続行する事が出来ません。\nHOMEボタンを押して、ゲームを終了して下さい。'
    assert fatal_end - fatal_offset == 165
    assert len(fatal_target.encode('utf-8')) <= 165
    assert not set(fatal_target.replace('\n', '')) - corpus
    references = {}
    setter = 143735360
    for label, word in [('direct_jal', 3 << 26 | setter >> 2 & 67108863), ('direct_j', 2 << 26 | setter >> 2 & 67108863), ('function_pointer_value', setter)]:
        references[label] = [f'0x{m.start() + BASE:08x}' for m in re.finditer(re.escape(struct.pack('<I', word)), data)]
    assert references == {'direct_jal': ['0x08815794'], 'direct_j': [], 'function_pointer_value': []}
    fatal = {'date': '2026-12-04', 'status': 'CONFIRMED_NATIVE_VISIBLE_SUPPLEMENT_NOT_APPLIED', 'source_elf': str(ELF), 'source_sha256': sha(ELF), 'offset': fatal_offset, 'offset_hex': hex(fatal_offset), 'va': '0x0897c210', 'encoding': 'UTF-8', 'source': fatal_source, 'target': fatal_target, 'source_payload_bytes': 165, 'owned_capacity_including_nul': 166, 'target_payload_bytes': len(fatal_target.encode('utf-8')), 'fits_original_payload': True, 'nul_offset': fatal_end, 'next_string_offset': fatal_end + 3, 'next_string': data[fatal_end + 3:data.index(0, fatal_end + 3)].decode('ascii'), 'following_alignment_zero_bytes': 2, 'direct_pointer_locations': ['0x0898d314'], 'setter': '0x08913a40', 'setter_references': references, 'existing_squirrel_binding_found': False, 'binding_search_limits': 'All exact directj/jal references and function-pointer values for the setter were checked. The only call is native startup, no pointer registration exists, and inspected global consumers are native. This establishes no existing exposed setter; it does not authorize inventing a new script-call API.', 'consumer_chain': ['data0x0898d314 contains0x0897c210', 'startup0x08815780-0x08815798 loads pointer, constructs string, calls setter0x08913a40', 'setter stores string global0x0899d4e8', 'UMD error branch0x089160cc-0x08916110 passes global to MPSPMessageDialogUtility constructor0x08910a8c and queues it', 'MPSPMessageDialogUtility stores supplied message at object+0x324'], 'patch_capacity_limit': 'Preserve bytes outside0x179210..0x1792b5, existingNUL ownership and following alignment. No ELF/encryptedEBOOT was modified by this audit.', 'target_missing_in_corpus_r3': [], 'runtime_font': 'PSP system dialog path; not proven to use the replaced MPSB game font', 'runtime_tested': False}
    FATAL_PROPOSAL.write_text(json.dumps(fatal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    keyboard_source = RawArrayStringPSB(name_raw.read_bytes())
    keyboard_receipt = read(keyboard_receipt_path)
    assert keyboard_receipt['status'] == 'PASS'
    assert len(keyboard_source.root) == 55 and len(keyboard_source.strings) == 98
    assert keyboard_source.root[54][0] == '記'
    assert keyboard_source.string_extents[95] == [10937, 10941]
    assert [x['path'] for x in keyboard_source.references if x['string_index'] == 95] == [[54, 0]]
    assert '符' in corpus
    keyboard_proposal = {'date': '2026-12-04', 'status': 'PASS_ISOLATED_CANDIDATE_NOT_YET_IN_CONFIG_ARCHIVE', 'surface': 'NameDialog symbol-category label', 'member': 'name', 'root_path': [54, 0], 'source': '記', 'target': '符', 'source_raw': str(name_raw), 'source_sha256': sha(name_raw), 'string_table_index': 95, 'utf8_offset': 10937, 'target_missing_in_corpus_r3': [], 'all_input_character_tables_must_remain_unchanged': True, 'consumer': 'namedialog.psbmain/4:open instructions83-86 printentry[0]; entry[1]isfunctionalinputrepertoire and not a label lookup key.', 'candidate_receipt': str(keyboard_receipt_path), 'candidate_receipt_sha256': sha(keyboard_receipt_path), 'candidate': keyboard_receipt['target'], 'candidate_sha256': keyboard_receipt['target_sha256'], 'provenance': '当前模型根据原始PSB根数组及NameDialog.print消费者补译；无外部翻译API。'}
    KEYBOARD_PROPOSAL.write_text(json.dumps(keyboard_proposal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    header = struct.unpack_from('<16sHHIIIIIHHHHHH', data)
    sections = [struct.unpack_from('<10I', data, header[6] + i * header[11]) for i in range(header[12])]
    name_sec = sections[header[13]]
    section_names = data[name_sec[4]:name_sec[4] + name_sec[5]]
    rodata = next((s for s in sections if section_names[s[0]:].split(b'\x00')[0] == b'.rodata'))
    rodata_text = []
    for m in re.finditer(b'[\\x09\\x0a\\x0d\\x20-\\xff]{3,}\\x00', data[rodata[4]:rodata[4] + rodata[5]]):
        try:
            text = m.group()[:-1].decode('utf-8')
        except UnicodeDecodeError:
            continue
        if re.search('[\u3040-ヿ㐀-鿿]', text):
            offset = rodata[4] + m.start()
            rodata_text.append({'offset': offset, 'va': f'0x{offset + BASE:08x}', 'source': text, 'classification': 'CONFIRMED_VISIBLE_UMD_FATAL' if offset == fatal_offset else 'INTERNAL_KINSOKU_FOLLOWING_CHARACTER_SET', 'reason': 'Native message constructor trace retained' if offset == fatal_offset else 'Exact punctuation/small-kana sequence also occurs in BasicRender.following; it is a line-breaking rule, not a phrase for display.'})
    assert len(rodata_text) == 2
    dormant = [{'location': f'script/override.psb:main/52:constructor.literal[{i}]', 'source': f.literals[i][1], 'classification': 'NOT_CONFIRMED_VISIBLE_ON_PSP', 'reason': reason} for i, reason in [(14, 'Used as initial dialog name but overwritten unconditionally by literal39 before construction returns; native segment.comment assignment is underps3 branch.'), (16, 'info.detail is applied to systemBackup only underps3 branch, not currentpsp branch.'), (18, 'Used as initial dialog name but overwritten unconditionally by literal41 before construction returns; native segment.comment assignment is underps3 branch.'), (20, 'info.gameDetail is applied to gameBackup only underps3 branch, not currentpsp branch.')]]
    report = {'date': '2026-12-04', 'status': 'BOUNDED_NATIVE_COVERAGE_REVIEW_WITH_CONFIRMED_SUPPLEMENTS', 'source_elf_sha256': sha(ELF), 'runtime_tested': False, 'resources_written': False, 'summary': {'confirmed_script_visible_supplements': len(items), 'confirmed_native_visible_supplements': 1, 'confirmed_name_keyboard_label_supplements': 1, 'target_characters_missing_from_corpus_r3': 0, 'rodata_utf8_japanese_runs': len(rodata_text)}, 'supplement_proposal': {'path': str(PROPOSAL), 'sha256': sha(PROPOSAL)}, 'native_fatal_proposal': {'path': str(FATAL_PROPOSAL), 'sha256': sha(FATAL_PROPOSAL)}, 'keyboard_label_proposal': {'path': str(KEYBOARD_PROPOSAL), 'sha256': sha(KEYBOARD_PROPOSAL)}, 'confirmed_visible': items + [fatal, keyboard_proposal], 'native_japanese_rodata_classification': rodata_text, 'confirmed_internal_identifiers': ['titleIdULJM06070, game/save path strings, opaque secureFileId, icon resource paths, config/backup schema field names: preserve exact identifiers; no translation applies.'], 'platform_or_reachability_residuals': dormant, 'native_psp_savedata_fields': {'PSP_parameter_base': 'MBackupUtilityobject+0x70 passed to sceUtility library importNID0x50c4cd57 at0x0890342c', 'TITLE': {'copy_call': '0x08903db0', 'source': 'manager+0x10', 'destination': 'utilityobject+0xf0, parameter+0x80', 'payload_limit': 127, 'script_source': 'override.psbmain/52constructor.literal22 via BackupManager.title', 'covered_by_supplement': True}, 'SAVEDATA_TITLE': {'copy_call': '0x08903dc4', 'source': 'segment+0x28', 'destination': 'utilityobject+0x170, parameter+0x100', 'payload_limit': 127, 'note': 'Source Japanese literal14/18 segment.comment assignments are underps3 branch. No additional JapanesePSPvalue proven; default segmentvalue not asserted.'}, 'SAVEDATA_DETAIL': {'copy_call': '0x08903dd8', 'source': 'segment+0x2c', 'destination': 'utilityobject+0x1f0, parameter+0x180', 'payload_limit': 1023, 'note': 'Source Japanese literal16/20 segment.detail assignments are underps3 branch. No additional JapanesePSPvalue proven; default segmentvalue not asserted.'}}, 'default_name': {'source': '彩雪', 'source_script': 'override.psbmain literals14-17', 'classification': 'ALREADY_CHINESE_NAME_KEEP_DYNAMIC_MACROS', 'reason': 'Default name remains彩雪; script form彩雪○ and$cf.playerName; are dynamic-name machinery. No additional default-name literal was found in the EBOOT.rodata Japanese run set.'}, 'name_keyboard': {'source': str(name_raw), 'production_raw_same_hash': sha(name_raw) == sha(name_prod), 'consumer': 'NameDialog.open loads config/name.psb.root and prints each entry[0]; selectChar splits chosenentry[1] into rows and displays a character selection grid. This is a game keyboard, not an EBOOT-embeddedOSK keyboard.', 'state': 'Complete rootarray decoded:55entries/98strings. root[50][0]=英 and root[52][0]=数 are validChinese labels retained. root[54][0]=記 is confirmed visible and isolatedcandidate changes only to符. Kana/kanji candidate strings are functionalinputdata and remainbyte-identical.', 'candidate': keyboard_proposal, 'limitation': 'Originalsource andconfigr1 preserved. Isolatedcandidate isvalidated, not yet evidence of finalarchive inclusion or emulatorinputrendering.'}, 'evidence': {'source_override_visible_fields': raw_script(source_override, 52, 20, 61), 'SaveSystem_psp_installer_branch': raw_script(save_script, 3, 80, 134), 'SaveSystem_ps3_only_segment_details': raw_script(save_script, 3, 132, 205), 'dollarS_substitution': raw_script(save_script, 15, 0, 28), 'keyboard_entry_drawing': raw_script(name_script, 4, 0, 95), 'fatal_startup': disasm(142694256, 142694300), 'fatal_setter': disasm(143735360, 143735376), 'fatal_native_UMD_branch': disasm(143745224, 143745300), 'message_constructor': disasm(143723148, 143723328)}, 'method_limits': ['This is a bounded static audit with consumers, not a claim of whole-executable coverage from strings.', 'UTF8.rodata scan excludes random instruction-byte false positives; nonliteral/runtime-assembled or differently encoded text is not disproven by this scan.', 'PSPsavedataTITLE/SAVEDATA_TITLE/SAVEDATA_DETAIL transfer sites are retained, butdefaultsegmenttext withoutPSPscriptassignment is not asserted tobeempty.', 'No native patch/re-encryption or newSquirrel binding was attempted.'], 'input_sha256': before}
    report['evidence']['PSP_savedata_title_field_copies'] = disasm(143670688, 143670752)
    report['evidence']['PSP_savedata_import_call'] = disasm(143668252, 143668276)
    report['evidence']['PSP_message_text_copy_and_import_call'] = disasm(143722576, 143722716)
    after = {str(p): sha(p) for p in watched}
    assert before == after, 'Read-only input changed during audit'
    report['inputs_unchanged'] = True
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    assert read(PROPOSAL)['count'] == 5 and read(REPORT)['inputs_unchanged']
    print(json.dumps({'proposal': str(PROPOSAL), 'proposal_sha256': sha(PROPOSAL), 'fatal_proposal': str(FATAL_PROPOSAL), 'fatal_proposal_sha256': sha(FATAL_PROPOSAL), 'report': str(REPORT), 'report_sha256': sha(REPORT), 'summary': report['summary']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
