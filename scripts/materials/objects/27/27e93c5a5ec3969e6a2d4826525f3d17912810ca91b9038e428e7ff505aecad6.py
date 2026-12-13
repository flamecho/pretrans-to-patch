"""Build native Flower & Snow scripts from verified, style-preserving targets."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from stcm_typed_rewrite import rewrite_soft, verify_soft

def build(work):
    out = work / 'scripts_ready'
    out.mkdir(exist_ok=True)
    stats = Counter()
    files = {}
    target_proof = json.loads((work / 'targets/proof.json').read_text('utf-8'))
    assert target_proof['layout_fitted']
    for archive in ('GAME_01', 'GAME_02'):
        for path in (work / 'targets' / archive).rglob('*.json'):
            relative = path.relative_to(work / 'targets' / archive).as_posix().removesuffix('.json')
            targets = {int(p): s for p, s in json.loads(path.read_text('utf-8')).items()}
            source = (work / 'scripts' / archive / relative).read_bytes()
            additions = [r for r in target_proof['additions'] if (r['archive'], r['file']) == (archive, relative)]
            patched, proof = rewrite_soft(source, targets, additions)
            if additions:
                verify_soft(source, patched, targets, additions)
            stats['scripts'] += 1
            stats['commands'] += proof['commands']
            stats['references'] += proof['references']
            stats['text_slots'] += proof['slots']
            stats['generation_' + str(proof['generation'])] += 1
            stats['inserted_soft_lines'] += proof['inserted_soft_lines']
            dest = out / archive / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(patched)
            files[archive + '/' + relative] = {'source_sha256': hashlib.sha256(source).hexdigest(), 'sha256': hashlib.sha256(patched).hexdigest(), 'bytes': len(patched)}
    assert stats['text_slots'] == 76624 and stats['inserted_soft_lines'] == 4
    report = {'counts': dict(stats), 'files': files, 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Native scripts and byte-exact inverse PASS', dict(stats), flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    build(p.parse_args().work)
