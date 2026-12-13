"""Bind every final native replacement and approved font to the release."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
from hyakki_intake import WORK, REPORT, save_json, sha256, load_cpk, progress
from hyakki_encoding import decode
import hyakki_font_preview as fonts

def read(name):
    return json.loads((REPORT / name).read_text('utf-8'))

def main():
    project = WORK / 'patcher_v0_1_0'
    manifest = json.loads((project / 'manifest.json').read_text('utf-8'))
    replacements = WORK / 'build/replacements'
    actual = {'/' + p.relative_to(replacements).as_posix().upper(): p for p in replacements.rglob('*') if p.is_file()}
    changed = {r['path']: r for r in manifest['files'] if 'operations' in r}
    assert set(actual) == set(changed) and len(changed) == 3
    for key, path in actual.items():
        assert len(path.read_bytes()) == changed[key]['target_size']
        assert sha256(path.read_bytes()) == changed[key]['target_sha256']
    frozen = (REPORT / 'frozen_translation_wording.jsonl').read_bytes()
    assert frozen == (REPORT / 'translation_wording_prepared.jsonl').read_bytes()
    wording = [json.loads(line) for line in frozen.decode('utf-8').splitlines()]
    layout_data = (REPORT / 'translation_layout_working.jsonl').read_bytes()
    layout = [json.loads(line) for line in layout_data.decode('utf-8').splitlines()]
    assert len(wording) == len(layout) == 28553
    assert all((a['identity'] == b['identity'] and a['translation'] == b['wrapped'].replace('\n', '') for a, b in zip(wording, layout)))
    native_grid = read('native_layout_cpu_proof.json')
    assert native_grid['layout_file_sha256'] == sha256(layout_data)
    assert native_grid['message_pages'] == 28359
    assert native_grid['all_visible_characters_and_lines_exact']
    assert not read('layout_context_review_pending.json')
    assert read('translation_layout_summary.json')['page_overflows'] == 0
    cpk_path = actual['/PSP_GAME/USRDIR/DATA/DATA0.CPK']
    cpk_proof = read('cpk_rebuild_proof.json')
    assert cpk_proof['target_sha256'] == sha256(cpk_path.read_bytes())
    assert read('native_cpk_growth_cpu_proof.json')['target_sha256'] == cpk_proof['target_sha256']
    archive = load_cpk().CPK(str(cpk_path))
    members = {r['id']: r for r in archive.entries}
    scripts = read('rebuilt_script_members_proof.json')
    script_map = {r['id']: r for r in scripts['members']}
    font_proof = read('complete_font_build_proof.json')
    font_map = {r['member_id']: r for r in font_proof['fonts']}
    assert len(script_map) == 128 and len(font_map) == 18
    required = set((REPORT / 'final_required_characters.txt').read_text('utf-8'))
    assert len(required) == 3104
    encoding = read('native_character_encoding_map.json')
    assert len(encoding['characters']) == 3106
    assert {int(r['codepoint'], 16) for r in encoding['characters']} == {ord(c) for c in required} | {32, 12288}
    large = set()
    import re
    for row in wording:
        for text in re.findall('\\[f size="200"\\](.*?)\\[/f\\]', row['translation'], re.S):
            large.update((c for c in text if not c.isspace()))
    fonts_checked = []
    for row in cpk_proof['members']:
        blob = archive.raw(members[row['id']])
        assert sha256(blob) == row['raw_sha256']
        if row['id'] in script_map:
            assert sha256(blob) == script_map[row['id']]['target_sha256']
        else:
            proof = font_map[row['id']]
            assert sha256(blob) == proof['sha256']
            parsed = fonts.read_fnt(blob)
            chars = large if parsed['size'] == 28 else required
            missing = chars - {chr(cp) for cp in parsed['glyphs']}
            assert not missing, (proof['file'], missing)
            fonts_checked.append({'file': proof['file'], 'sha256': sha256(blob), 'glyphs': len(parsed['glyphs']), 'required_missing': 0, 'approved_samples_exact': proof['approved_glyphs_exact']})
    archive.f.close()
    assert len(fonts_checked) == 18
    pgd = read('pgd_rebuild_proof.json')
    assert pgd['rebuilt']['sha256'] == sha256(actual['/PSP_GAME/INSDIR/DATA0.DNS'].read_bytes())
    assert pgd['rebuilt']['plaintext_sha256'] == cpk_proof['target_sha256']
    assert pgd['independent_c_decryption_exact'] and pgd['noop_exact']
    executable = read('native_executable_build_proof.json')
    assert executable['translated']['container_sha256'] == sha256(actual['/PSP_GAME/SYSDIR/EBOOT.BIN'].read_bytes())
    image = (WORK / 'build/translated_EBOOT.elf').read_bytes()[192:]
    for row in read('native_ui_translation_inventory.json'):
        start = row['address']
        assert decode(image[start:image.index(0, start)], image) == row['translation']
    proof = {'status': 'PASS', 'version': '0.1.0', 'disc_id': 'ULJM06184', 'frozen_wording_sha256': sha256(frozen), 'layout_sha256': sha256(layout_data), 'payload_sha256': sha256((project / 'payload.zip').read_bytes()), 'source_internal_files': len(manifest['files']), 'changed_internal_files': len(changed), 'messages': scripts['messages'], 'choices': scripts['choices'], 'all_146_changed_cpk_members_bound_to_native_proofs': True, 'native_grid_pages': native_grid['message_pages'], 'required_nonspace_characters': len(required), 'fonts': fonts_checked, 'native_encoding_characters_including_two_spaces': len(encoding['characters']), 'all_frozen_wording_unchanged_after_removing_soft_lf': True, 'ui_slots': executable['ui_slots'], 'default_names': executable['default_name_getters_cpu'], 'authenticated_install_cache_matches_disc_cpk': True, 'runtime_tested': False}
    save_json(REPORT / 'final_native_release_closure.json', proof)
    progress('最终3个内部替换文件与载荷、冻结译文、原生回读及18份批准字库逐项绑定；3104个非空白用字无缺字，另含两种空格共3106个编码字符，软换行去除后正文完全一致。')
if __name__ == '__main__':
    main()
