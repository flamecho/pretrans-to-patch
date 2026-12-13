"""Incremental typed edits against preserved released resources, with inverse proof."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
from collections import defaultdict, Counter
import sys, json, hashlib, struct
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_2f0225b513'), _ptp_config.value('input_b97bcaa112')]
from ghp_revision_format import rewrite, verify, layout, u
from audit_baseline import objects
from bws_gbnl import read as gbread, rewrite as gbrewrite
from build_bws_patch import repack
from prepare_revision import dump
from semantic_layout import strip_soft

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    edits = defaultdict(dict)
    selectors = defaultdict(dict)
    layout_count = 0
    for line in (WORK / 'layout_fields.jsonl').open(encoding='utf-8'):
        r = json.loads(line)
        target = r['layout']
        assert strip_soft(target) == strip_soft(r['reviewed']), (r['id'], 'wording freeze')
        if target != r['baseline']:
            edits[r['file']][r['baseline_field']] = target
            selectors[r['file']][r['baseline_field']] = {'command': r['command_index'], 'literal': r['literal_index'], 'source_field': r['source_field']}
            layout_count += target != r['reviewed']
    replacements = defaultdict(dict)
    proofs = {}
    out = WORK / 'rebuilt_scripts'
    out.mkdir(exist_ok=True)
    for file, values in edits.items():
        original = (WORK / 'baseline/scripts' / file).read_bytes()
        result, proof = rewrite(original, values)
        actual, independent = verify(original, result, values)
        assert actual == values
        dest = out / file
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(result)
        archive, member = file.split('/', 1)
        replacements[archive][member] = result
        proofs[file] = {'baseline_sha256': sha(original), 'output_sha256': sha(result), 'proof': proof, 'inverse_verified': independent, 'targets': values, 'selectors': selectors[file]}
        print('SCRIPT PASS', file, len(values), flush=True)
    tables = json.loads((WORK / 'reviewed_gbnl_translations.json').read_text('utf-8'))
    grouped = defaultdict(dict)
    for r in tables:
        grouped[r['file']][r['row'], r['column']] = r['translation']
    tproof = {}
    tableout = WORK / 'rebuilt_tables'
    tableout.mkdir(exist_ok=True)
    for name, values in grouped.items():
        original = (WORK / 'baseline/tables/DATABASE' / name).read_bytes()
        before = gbread(original)
        result = gbrewrite(original, values)
        after = gbread(result)
        assert before['header'][:10] == after['header'][:10] and before['header'][11:] == after['header'][11:]
        assert before['columns'] == after['columns']
        prefix = bytearray(result[:before['header'][11]])
        changed = []
        for a, b in zip(before['values'], after['values']):
            assert (a['row'], a['column']) == (b['row'], b['column'])
            assert b['text'] == values.get((a['row'], a['column']), a['text'])
            if a['text'] != b['text']:
                changed.append([a['row'], a['column']])
                struct.pack_into('<Q', prefix, a['row'] * before['header'][7] + a['column'], a['offset'])
        assert prefix == original[:before['header'][11]]
        assert original[before['header'][11]:before['pool_end']] == result[before['header'][11]:before['pool_end']]
        (tableout / name).write_bytes(result)
        replacements['SYSTEM']['DATABASE/' + name] = result
        tproof[name] = {'source_sha256': sha(original), 'output_sha256': sha(result), 'changed': changed, 'numeric_and_keys_unchanged': True, 'values': [{'row': row, 'column': col, 'translation': t} for (row, col), t in values.items()]}
        print('GBNL PASS', name, len(changed), flush=True)
    for name in ('advfont', 'sysfont'):
        replacements['SYSTEM']['WINDOW/FONT/' + name + '.ffu'] = (WORK / 'fonts' / (name + '.ffu')).read_bytes()
    cpks = {}
    cpkdir = WORK / 'cpk_revision'
    cpkdir.mkdir(exist_ok=True)
    for name in ('STORY_01', 'STORY_02', 'SYSTEM'):
        cpks[name + '.CPK'] = repack(WORK / 'baseline' / (name + '.CPK'), cpkdir / (name + '.CPK'), replacements[name])
        cpks[name + '.CPK']['updated_members'] = sorted(replacements[name])
        print('CPK PASS', name, cpks[name + '.CPK']['updated'], flush=True)
    dump('revision_script_proofs.json', proofs)
    dump('revision_table_proofs.json', tproof)
    dump('revision_cpk_proofs.json', cpks)
    print('RESOURCE BUILD PASS', 'scripts', len(proofs), 'layout fields', layout_count, 'tables', len(tproof), flush=True)
if __name__ == '__main__':
    main()
