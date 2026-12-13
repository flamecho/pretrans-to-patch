"""Read-only comparison of archived generic helpers with both final candidates."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import collections
import hashlib
import json
import sys
from pathlib import Path
SKILL = Path(_ptp_config.value('input_96f157d6b4'))
sys.path[:0] = [str(SKILL / 'scripts'), str(SKILL / 'dependencies/python/cp313-win_amd64')]
from _lib import utage_book as book
from _lib import il2cpp_literals as metadata
import UnityPy
HERE = Path(__file__).resolve().parent

def rows(path):
    return [json.loads(line) for line in path.read_text('utf-8').splitlines()]

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    reports = []
    for game, version, patch, title, schema in (('sidea', '101', '0.1.0', '01005CF02300A000', 'metadata31-pairs'), ('sidez', '102', '0.1.5', '0100BB80260C2000', 'metadata39-triples')):
        root = Path(f"{_ptp_config.value('input_1fe2943d64')}{game}_retour")
        source = root / f'romfs_v{version}/Data'
        target = root / f'build/candidate_v{patch}/atmosphere/contents/{title}/romfs/Data'
        original = UnityPy.load(str(source / 'sharedassets1.assets'))
        final = UnityPy.load(str(target / 'sharedassets1.assets'))
        ui = rows(root / 'native_ui/ui_ledger.jsonl')
        speakers = {r['source']: r['target'] for r in ui if r['surface'] == 'speaker_literal'}
        grouped = collections.defaultdict(list)
        for r in rows(root / 'story_final.jsonl'):
            grouped[r['pid']].append(r)
        all_books = []
        for obj in original.objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            head = obj.parse_monobehaviour_head()
            if head.m_Script and head.m_Script.deref_parse_as_object().m_ClassName == 'AdvImportBook':
                raw = obj.get_raw_data()
                assert book.patch_cells(raw, {})[0] == raw
                all_books.append(obj.path_id)
        cell_count = 0
        for pid, entries in grouped.items():
            raw = original.file.objects[pid].get_raw_data()
            parsed = book.parse(raw)
            edits = {}
            for row in entries:
                sheet = parsed['sheets'][row['sheet']]
                header = sheet['rows'][sheet['header_row']]['cells']
                for column in ('Text', 'Japanese'):
                    edits[row['sheet'], row['row'], header.index(column)] = (row['source'], row['target'])
                if row['cmd'] in ('', 'TextMultiVoice') and row['speaker'] in speakers:
                    edits[row['sheet'], row['row'], header.index('Arg1')] = (row['speaker'], speakers[row['speaker']])
            output, proof = book.patch_cells(raw, edits)
            assert output == final.file.objects[pid].get_raw_data(), (game, pid)
            assert proof['exact_inverse'] and proof['cache_bytes_unchanged']
            cell_count += proof['cells_changed']
        print(game, 'books', len(grouped), 'exact final bytes PASS', flush=True)
        path = Path('Managed/Metadata/global-metadata.dat')
        literal_edits = {r['literal']: (r['source'], r['target']) for r in ui if r['surface'] == 'native_metadata'}
        output, proof = metadata.rewrite((source / path).read_bytes(), literal_edits, schema=schema)
        assert output == (target / path).read_bytes(), game
        reports.append(dict(game=game, books=len(grouped), all_books_strict_identity=len(all_books), all_book_path_ids=all_books, cells_changed=cell_count, book_output_identical_to_verified_final=True, exact_inverse_for_all_books=True, metadata_schema=schema, metadata_identical_to_verified_final=True, metadata_proof=proof))
        print(game, schema, 'exact final metadata PASS', flush=True)
    report = dict(status='PASS', runtime_tested=False, games=reports, helper_sha256={name: sha((SKILL / 'scripts/_lib' / name).read_bytes()) for name in ('utage_book.py', 'il2cpp_literals.py')})
    (HERE / 'reusable_helpers_acceptance.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    main()
