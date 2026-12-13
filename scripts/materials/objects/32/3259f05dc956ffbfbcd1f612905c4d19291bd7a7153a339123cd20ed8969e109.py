"""Rebuild native Beasts fields and verify the one added message-wrapper call."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from stcm_typed_rewrite import rewrite_soft, verify_soft

def build(work):
    targets_proof = json.loads((work / 'targets/proof.json').read_text('utf-8'))
    assert targets_proof['layout_fitted']
    out = work / 'scripts_ready'
    out.mkdir(exist_ok=True)
    stats = Counter()
    files = {}
    for archive in ('STORY_01', 'STORY_02'):
        for p in (work / 'targets' / archive).rglob('*.json'):
            relative = p.relative_to(work / 'targets' / archive).as_posix().removesuffix('.json')
            targets = {int(f): s for f, s in json.loads(p.read_text('utf-8')).items()}
            source = (work / 'scripts' / archive / relative).read_bytes()
            extra = [a for a in targets_proof['additions'] if (a['archive'], a['file']) == (archive, relative)]
            patched, proof = rewrite_soft(source, targets, extra)
            if extra:
                verify_soft(source, patched, targets, extra)
            assert proof['generation'] == 2
            stats['scripts'] += 1
            stats['commands'] += proof['commands']
            stats['references'] += proof['references']
            stats['text_fields'] += proof['slots']
            stats['inserted_soft_lines'] += len(extra)
            dest = out / archive / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(patched)
            files[archive + '/' + relative] = {'source_sha256': hashlib.sha256(source).hexdigest(), 'sha256': hashlib.sha256(patched).hexdigest(), 'bytes': len(patched)}
    assert stats['text_fields'] == 80103 and stats['inserted_soft_lines'] == 1
    result = {'counts': dict(stats), 'files': files, 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Beasts native script inverse PASS', dict(stats), flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    build(p.parse_args().work)
