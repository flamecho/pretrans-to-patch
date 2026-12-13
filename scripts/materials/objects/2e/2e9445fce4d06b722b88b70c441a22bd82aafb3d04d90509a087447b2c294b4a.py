from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import tempfile
import json
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_haruka6_patch as builder

def main() -> None:
    parser = argparse.ArgumentParser(description='Restore dedicated glossary labels after overlapping fixed-table translation.')
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    resolver = builder.TranslationResolver(*builder.load_translations(args.work / 'translations.sqlite'))
    dictionary_terms, _, _ = builder.load_dictionary_terms(resolver, args.work)
    mapping = json.loads((args.candidate / 'carrier_map.json').read_text(encoding='utf-8'))
    carriers = {character: int(code, 16) for character, code in mapping.items()}

    def encode_display(text: str) -> bytes:
        output = bytearray()
        for character in text:
            if ord(character) < 128:
                output.append(ord(character))
            elif builder.is_native_symbol(character):
                output.extend(character.encode('cp932'))
            else:
                code = carriers[character]
                output.extend((code >> 8, code & 255))
        return bytes(output)
    report = json.loads(args.report.read_text(encoding='utf-8'))
    for game, filename, entry_index, game_key in (('ORG', 'DATA_ORG.BIN', 914, 'main'), ('PK', 'DATA_PK.BIN', 1302, 'fd')):
        source = builder.CDAR(args.source / filename)
        candidate = builder.CDAR(args.candidate / filename)
        temporary = args.candidate / f'.{filename}.dictionary-label-repair.tmp'
        target_path = args.candidate / filename
        if temporary.exists():
            raise FileExistsError(temporary)
        try:
            original = source.data(entry_index)
            updated = bytearray(candidate.data(entry_index))
            anchor = original.rfind('ダリウス'.encode('cp932'))
            if anchor < 4:
                raise ValueError((filename, 'glossary anchor missing'))
            base = anchor - 4
            rewritten = 0
            for record_id in range(1200):
                record_offset = base - 64 + record_id * 64
                if record_offset + 64 > len(original):
                    break
                raw = original[record_offset + 4:record_offset + 24].split(b'\x00', 1)[0]
                if not raw:
                    continue
                try:
                    source_label = raw.decode('cp932')
                except UnicodeError:
                    continue
                target = dictionary_terms[game_key].get(source_label)
                if target is None:
                    continue
                encoded = encode_display(target)
                if len(encoded) > 20:
                    raise ValueError((filename, 'glossary label exceeds native field', source_label, target))
                field_start = record_offset + 4
                updated[field_start:field_start + 20] = encoded + b'\x00' + b'\x00' * (19 - len(encoded))
                updated[record_offset + 24:record_offset + 44] = b'\x00' * 20
                rewritten += 1
            if rewritten != 397:
                raise ValueError((filename, 'unexpected glossary label count', rewritten))
            archive_builder = builder.CDARBuilder(candidate)
            archive_builder.replace(entry_index, bytes(updated))
            result = archive_builder.write(temporary)
        finally:
            source.close()
            candidate.close()
        os.replace(temporary, target_path)
        result['changed_entries'] = report['files'][filename]['archive']['changed_entries']
        report['files'][filename]['archive'] = result
        report['files'][filename]['sha256'] = result['sha256']
        print(game, 'glossary labels restored', rewritten, result['sha256'], flush=True)
    common_path = args.candidate / 'DATA_CMN.BIN'
    common_temporary = args.candidate / '.DATA_CMN.BIN.nested-repair.tmp'
    if common_temporary.exists():
        raise FileExistsError(common_temporary)
    common = builder.CDAR(common_path)
    source_common = builder.CDAR(args.source / 'DATA_CMN.BIN')
    common_builder = builder.CDARBuilder(common)
    nested_results = {}
    with tempfile.TemporaryDirectory(prefix='haruka6_dictionary_nested_', dir=args.work) as temp_name:
        temp_dir = Path(temp_name)
        try:
            for nested_index, filename in ((1363, 'DATA_ORG.BIN'), (1491, 'DATA_PK.BIN')):
                source_root = builder.CDAR(args.source / filename)
                candidate_root = builder.CDAR(args.candidate / filename)
                nested_path = temp_dir / f'source_{nested_index}.cdar'
                source_nested_path = temp_dir / f'original_{nested_index}.cdar'
                source_nested_path.write_bytes(source_common.data(nested_index))
                original_nested = builder.CDAR(source_nested_path)
                nested_path.write_bytes(common.data(nested_index))
                nested = builder.CDAR(nested_path)
                nested_builder = builder.CDARBuilder(nested)
                try:
                    root_by_hash: dict[int, list[int]] = {}
                    for index, resource_hash in enumerate(source_root.hashes):
                        root_by_hash.setdefault(resource_hash, []).append(index)
                    candidate_by_hash: dict[int, list[int]] = {}
                    for index, resource_hash in enumerate(candidate_root.hashes):
                        candidate_by_hash.setdefault(resource_hash, []).append(index)
                    mapped = unmatched = 0
                    for index, resource_hash in enumerate(nested.hashes):
                        source_matches = root_by_hash.get(resource_hash, [])
                        candidate_matches = candidate_by_hash.get(resource_hash, [])
                        if not source_matches:
                            if nested.data(index) != original_nested.data(index):
                                raise AssertionError(('unmatched nested resource differs', nested_index, index))
                            unmatched += 1
                            continue
                        if len(source_matches) != 1 or len(candidate_matches) != 1:
                            raise AssertionError(('ambiguous nested resource hash', nested_index, resource_hash))
                        root_index = source_matches[0]
                        source_data = source_root.data(root_index)
                        original_data = original_nested.data(index)
                        if original_data != source_data:
                            raise AssertionError(('nested source resource differs', nested_index, index, root_index))
                        candidate_data = candidate_root.data(candidate_matches[0])
                        if nested.data(index) != candidate_data:
                            nested_builder.replace(index, candidate_data)
                        mapped += 1
                    patched_nested_path = temp_dir / f'candidate_{nested_index}.cdar'
                    result = nested_builder.write(patched_nested_path)
                    common_builder.replace(nested_index, patched_nested_path.read_bytes())
                    nested_results[str(nested_index)] = {'game': 'ORG' if filename == 'DATA_ORG.BIN' else 'PK', 'mapped_entries': mapped, 'unmatched_entries_preserved': unmatched, 'changed_entries': result['changed_entries'], 'sha256': result['sha256']}
                finally:
                    nested.close()
                    original_nested.close()
                    source_root.close()
                    candidate_root.close()
            common_result = common_builder.write(common_temporary)
        finally:
            common.close()
            source_common.close()
    common_result['changed_entries'] = report['common_archive']['changed_entries']
    os.replace(common_temporary, common_path)
    report['embedded_script_archives'] = nested_results
    report['common_archive'] = common_result
    print('nested script copies synchronized', nested_results, flush=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    main()
