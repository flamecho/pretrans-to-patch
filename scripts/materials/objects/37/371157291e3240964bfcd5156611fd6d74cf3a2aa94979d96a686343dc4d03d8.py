"""Authenticate the current effective RomFS, then extract selected UI texture atlases only."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_f19fb60a64 as _ptp_config
import hashlib
import json
from pathlib import Path
import intake_resources as intake
from project_io import WORK, progress, save_json, sha
OUT = WORK / 'analysis/ui_texture_candidates'
GROUPS = {'title', 'chapter', 'storylist_sel', 'chara_select', 'chara_info', 'summary_title', 'summary_title_addon', 'summary_addon', 'extra', 'rights', 'other'}

def main():
    identity_path = WORK / 'analysis/package_identity.json'
    identities = json.loads(identity_path.read_text(encoding='utf-8'))
    for row in identities:
        source = Path(row['nsp'])
        assert source.is_file(), str(source)
        entries = intake.B.pfs0_list(str(source))
        for content in row['contents']:
            match, = [item for item in entries if item[0] == content['id'] + '.nca']
            assert match[2] == content['bytes'], (str(source), content['id'])
            digest = hashlib.sha256()
            with source.open('rb') as stream:
                stream.seek(match[1])
                remaining = match[2]
                while remaining:
                    chunk = stream.read(min(8 << 20, remaining))
                    assert chunk
                    digest.update(chunk)
                    remaining -= len(chunk)
            assert digest.hexdigest() == content['sha256'], (str(source), content['id'])
        row['source_path_present_and_cnmt_nca_hashes_reverified'] = True
    keys = intake.B.load_keys(_ptp_config.value('input_5d9aeb48a5'))
    packages, opened = ([], [])
    try:
        for identity in identities:
            source = Path(identity['nsp'])
            entries = intake.B.pfs0_list(str(source))
            meta_entry, = [entry for entry in entries if '.cnmt.' in entry[0]]
            meta = intake.quiet(intake.cnmt, source, meta_entry[1], keys)
            for content in meta['contents']:
                if content['kind'] == 6:
                    continue
                assert any((row['id'] == content['id'] and row['bytes'] == content['bytes'] and (row['sha256'] == content['sha256']) for row in identity['contents']))
            ticket, = [entry for entry in entries if entry[0].endswith('.tik')]
            ticket_path = WORK / 'packages/tickets' / ticket[0]
            assert ticket_path.is_file()
            content_rows = []
            for content in meta['contents']:
                if content['kind'] == 6:
                    continue
                match, = [entry for entry in entries if entry[0] == content['id'] + '.nca']
                nca = intake.quiet(intake.B.Nca, str(source), keys, str(ticket_path), off=match[1], size=match[2])
                opened.append(nca)
                content_rows.append((content, nca))
            packages.append((meta, content_rows))
        base, = [package for package in packages if package[0]['kind'] == 128]
        update, = [package for package in packages if package[0]['kind'] == 129]
        base_nca, = [nca for row, nca in base[1] if row['kind'] == 1]
        update_nca, = [nca for row, nca in update[1] if row['kind'] == 1]
        base_section, _, base_files = intake.view_for(base_nca)
        _, view, effective_files = intake.view_for(update_nca, base_section)
        effective_lookup = {name: (offset, size) for name, offset, size in effective_files}
        base_lookup = {name: (offset, size) for name, offset, size in base_files}
        OUT.mkdir(parents=True, exist_ok=True)
        selected, omitted = ([], [])
        for name, offset, size in effective_files:
            if not name.startswith('Archive/texture~'):
                continue
            basename = Path(name).name
            group = basename.split('texture~', 1)[1].split('~', 1)[0]
            if group not in GROUPS:
                continue
            raw = view.read(offset, size)
            record = {'name': name, 'bytes': size, 'sha256': sha(raw), 'group': group, 'signature': raw[:16].hex(), 'verified_effective_update_block_count': len(view.checked)}
            if name in base_lookup:
                old = base_section.vread(*base_lookup[name]) if hasattr(base_section, 'vread') else base_section.read(*base_lookup[name])
                record['base_sha256'] = sha(old)
            if not raw.startswith(b'SCNE'):
                omitted.append({**record, 'reason': 'unexpected_texture_archive_signature'})
                continue
            target = OUT / Path(name).name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                assert target.read_bytes() == raw, str(target)
            else:
                target.write_bytes(raw)
            selected.append({**record, 'path': str(target)})
        save_json(OUT / 'inventory.json', selected)
        save_json(OUT / 'omitted.json', omitted)
        save_json(OUT / 'package_identity_recheck.json', identities)
        progress(f'UI纹理输入已认证并解出{len(selected)}张候选图（{len(GROUPS)}类），每个来源NCA与CNMT哈希复核通过；未提取或修改CG类资源。')
        print(json.dumps({'selected': len(selected), 'groups': sorted(GROUPS), 'omitted_non_texture_or_invalid': len(omitted), 'effective_blocks_authenticated': len(view.checked)}, ensure_ascii=False, indent=2))
    finally:
        for nca in opened:
            nca.f.close()
if __name__ == '__main__':
    main()
