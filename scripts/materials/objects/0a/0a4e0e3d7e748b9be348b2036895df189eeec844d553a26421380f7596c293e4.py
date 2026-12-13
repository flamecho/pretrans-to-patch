"""Build source-locked patch resources after wording/layout/native checks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
import shutil
from intake_source import open_source, EmbeddedCpk, OLD, cpk
from font_format import read_font, utf8key
VERSION = '1.1.0'
TITLE = '0100C1E0102B8000'
BUILD = '0706A033BC488BA23D1AB843365039AC6B9E6BBB000000000000000000000000'

def write_checked(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        assert path.read_bytes() == raw, ('existing candidate differs', str(path))
    else:
        path.write_bytes(raw)

def native_patch():
    flat = (WORK / 'main.flat').read_bytes()
    at = 2408152
    old = '新しいセーブデータ'.encode('utf-8') + b'\x00'
    new = '新建存档数据'.encode('utf-8') + b'\x00'
    assert flat[at:at + len(old)] == old and len(new) <= len(old)
    new = new.ljust(len(old), b'\x00')
    offset = at + 256
    patch = b'PATCH' + offset.to_bytes(3, 'big') + len(new).to_bytes(2, 'big') + new + b'EOF'
    image = bytearray(flat)
    image[offset - 256:offset - 256 + len(new)] = patch[10:-3]
    assert image[at:at + len(old)] == new
    assert image[:at] == flat[:at] and image[at + len(old):] == flat[at + len(old):]
    report = {'source_flat_sha256': sha(flat), 'build_id': BUILD, 'record_offset': offset, 'mapped_offset': at, 'source_offset_bias': 256, 'old': old.hex(), 'new': new.hex(), 'ips_sha256': sha(patch), 'reconstructed_sha256': sha(image), 'changed_instructions': 0, 'runtime_tested': False, 'loader_reference_retrieval': 'Online re-fetch unavailable (DNS); conventional Atmosphere mapped-module+NSO-header IPS addressing. Final package is a static test candidate.'}
    dump('build/native_save_label.json', report)
    return patch

def main():
    state = json.loads((WORK / 'wording_review/state.json').read_text('utf-8'))
    layout = json.loads((WORK / 'layout/report.json').read_text('utf-8'))
    assert state['wording_frozen'] and layout['issues'] == 0
    assert layout['wording_sha256'] == state['frozen_pages_sha256']
    assert sha((WORK / 'layout/pages.jsonl').read_bytes()) == layout['layout_sha256']
    audit = json.loads((WORK / 'layout/audit.json').read_text('utf-8'))
    review = json.loads((WORK / 'layout/semantic_review.json').read_text('utf-8'))
    assert audit['layout_sha256'] == review['layout_sha256'] == layout['layout_sha256']
    assert not audit['failures'] and review['status'] == 'reviewed'
    proof = json.loads((WORK / 'native_analysis/approved_fonts_native_proof.json').read_text('utf-8'))
    assert all((r['checked'] == len(json.loads((WORK / 'fonts_final/required_characters.json').read_text('utf-8'))) for r in proof['font_native_coverage']))
    assert all((r['font_sha256'] == sha((WORK / 'fonts_final' / (r['native'] + '.ffu')).read_bytes()) for r in proof['font_native_coverage']))
    body = json.loads((WORK / 'layout/field_targets.json').read_text('utf-8'))
    targets = {f: {int(k): v for k, v in changes.items()} for f, changes in body.items()}
    for row in json.loads((WORK / 'wording_review/other_targets.json').read_text('utf-8')):
        old = targets.setdefault(row['file'], {}).get(row['field'])
        assert old is None or old == row['target']
        targets[row['file']][row['field']] = row['target']
    script_proofs = []
    replacements = defaultdict(dict)
    for index, (name, changes) in enumerate(sorted(targets.items())):
        original = (WORK / 'source' / name).read_bytes()
        patched, stats = typed.rewrite(original, changes)
        actual, verified = typed.verify(original, patched, changes)
        assert actual == changes
        archive, member = name.split('/', 1)
        if patched != original:
            write_checked(WORK / 'build/changed' / name, patched)
            replacements[archive + '.cpk'][member] = patched
        script_proofs.append({'file': name, 'original_sha256': sha(original), 'patched_sha256': sha(patched), **verified, 'changed': patched != original, 'exact_inverse_verified': True, 'commands_inserted': 0})
        if index and index % 65 == 0:
            progress(f'脚本原生回写及引用逆变换已核验{index}/{len(targets)}个文件；未插入/删除翻页或分支指令。')
    table_rows = json.loads((WORK / 'layout/table_targets.json').read_text('utf-8'))
    frozen_tables = json.loads((WORK / 'wording_review/table_targets.json').read_text('utf-8'))
    assert len(table_rows) == len(frozen_tables)
    for a, b in zip(frozen_tables, table_rows):
        assert {k: v for k, v in a.items() if k != 'target'} == {k: v for k, v in b.items() if k != 'target'}
        assert a['target'].replace('#n', '') == b['target'].replace('#n', '')
    grouped = defaultdict(list)
    for row in table_rows:
        grouped[row['file']].append(row)
    table_proofs = []
    for name, rows in sorted(grouped.items()):
        files = list((WORK / 'source/SYSTEM').rglob(name))
        assert len(files) == 1
        path = files[0]
        original = path.read_bytes()
        member = path.relative_to(WORK / 'source/SYSTEM').as_posix()
        if rows[0]['kind'] == 'GSTL':
            vals = {r['key']: r['target'] for r in rows}
            patched, changed = gstl.rewrite(original, vals)
            before, after = (gstl.read(original), gstl.read(patched))
            assert all((b['value'] == vals.get(a['key'], a['value']) for a, b in zip(before['rows'], after['rows'])))
            assert [(r['id'], r['key'], r['key_offset']) for r in before['rows']] == [(r['id'], r['key'], r['key_offset']) for r in after['rows']]
        else:
            vals = {(r['row'], r['column']): r['target'] for r in rows}
            patched = gbnl.rewrite(original, vals)
            before, after = (gbnl.read(original), gbnl.read(patched))
            changed = [(a['row'], a['column']) for a, b in zip(before['values'], after['values']) if a['text'] != b['text']]
            prefix = bytearray(patched[:before['header'][11]])
            for r in before['values']:
                key = (r['row'], r['column'])
                if key in vals:
                    struct.pack_into('<Q', prefix, r['row'] * before['header'][7] + r['column'], r['offset'])
            assert bytes(prefix) == original[:before['header'][11]]
        if patched != original:
            write_checked(WORK / 'build/changed/SYSTEM' / member, patched)
            replacements['SYSTEM.cpk'][member] = patched
        table_proofs.append({'file': name, 'kind': rows[0]['kind'], 'selected_values': len(rows), 'changed_values': len(changed), 'original_sha256': sha(original), 'patched_sha256': sha(patched), 'keys_ids_and_scalars_preserved': True})
    for path in (WORK / 'source/SYSTEM').rglob('*.ffu'):
        member = path.relative_to(WORK / 'source/SYSTEM').as_posix()
        blob = (WORK / 'fonts_final' / path.name).read_bytes()
        replacements['SYSTEM.cpk'][member] = blob
    dump('build/script_targets.json', {f: {str(k): v for k, v in t.items()} for f, t in targets.items()})
    dump('build/script_proofs.json', script_proofs)
    dump('build/table_proofs.json', table_proofs)
    inputs = {p: sha((WORK / p).read_bytes()) for p in ['wording_review/frozen_pages.jsonl', 'wording_review/table_targets.json', 'wording_review/other_targets.json', 'layout/pages.jsonl', 'layout/field_targets.json', 'layout/table_targets.json', 'layout/semantic_review.json', 'native_analysis/dictionary_proof.json', 'font_approval.json']}
    inputs.update({'fonts_final/' + p.name: sha(p.read_bytes()) for p in (WORK / 'fonts_final').glob('*.ffu')})
    dump('build/input_manifest.json', inputs)
    nca, files, identity = open_source()
    try:
        for name, at, length in files:
            key = Path(name).name
            if key not in replacements:
                continue
            blob = nca.read(at, length)
            assert len(blob) == length
            write_checked(WORK / 'source_cpk' / key, blob)
    finally:
        nca.f.f.close()
    env = {'struct': struct, 'UTF': cpk.UTF, 'TYPE_SIZE': cpk.TYPE_SIZE, 'utf_decrypt': cpk.utf_decrypt}
    tree = ast.parse((TOOLS / 'build_bws_patch.py').read_text('utf-8'))
    node = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'patch_utf'))
    exec(compile(ast.Module(body=[node], type_ignores=[]), 'isolated_cpk_utf_patch', 'exec'), env)
    legacy.repack_mode2.__globals__.update(CPK=cpk.CPK, patch_utf=env['patch_utf'])
    cpk_proofs = {}
    stage = WORK / 'release_stage_v1_1_0'
    for name, changes in sorted(replacements.items()):
        dest = stage / 'atmosphere/contents' / TITLE / 'romfs/CONTENTS' / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        prior = WORK / ('build/' + name + '.repack.json')
        if dest.exists():
            assert prior.exists(), 'Read back incomplete output before resuming'
            report = json.loads(prior.read_text('utf-8'))
            assert report['output_sha256'] == sha(dest.read_bytes())
        else:
            report = legacy.repack_mode2(WORK / 'source_cpk' / name, dest, changes)
            dump('build/' + name + '.repack.json', report)
        cpk_proofs[name] = report
        progress(f"{name}重建与逐成员回读完成：改动{report['updated']}项，未改动成员压缩字节、ITOC和尾部保持。")
    ips = native_patch()
    write_checked(stage / 'atmosphere/exefs_patches/Shinobi_ZH_1_1_0' / (BUILD + '.ips'), ips)
    dump('build/resource_report.json', {'version': VERSION, 'title_id': TITLE, 'build_id': BUILD, 'scripts': len(script_proofs), 'changed_scripts': sum((p['changed'] for p in script_proofs)), 'table_values': len(table_rows), 'cpk': cpk_proofs, 'native_save_label': '新建存档数据', 'runtime_tested': False, 'release_status': 'static-test-candidate'})
    progress('新版原生资源构建完成；进入独立ZIP回读、字体及冻结正文检查。尚未宣布验收，不清理工作目录。')
if __name__ == '__main__':
    main()
