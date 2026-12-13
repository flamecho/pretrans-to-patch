"""Build exact native resource overrides; unchanged compressed members stay exact."""
from pathlib import Path
import json
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'adapters'))
from cpk_stream_repack import repack, verify

def main():
    output = HERE / 'cpk_release'
    output.mkdir(exist_ok=True)
    game = {p.relative_to(HERE / 'scripts_ready').as_posix(): p for p in (HERE / 'scripts_ready/script').iterdir()}
    system = {'window/font/' + p.name: p for p in (HERE / 'font_ready').glob('*.ffu')}
    assert len(game) == 712 and len(system) == 3, (len(game), len(system))
    proofs = {}
    for name, replacements in (('GAME.cpk', game), ('SYSTEM.cpk', system)):
        src = HERE / 'resources/CONTENTS' / name
        dst = output / name
        if dst.exists():
            assert (HERE / 'reports/container_release_proof.json').exists(), 'Review partial output before retry'
            proofs[name] = verify(src, dst, replacements)
        else:
            proofs[name] = repack(src, dst, replacements)
        print(name, proofs[name], flush=True)
    (HERE / 'reports/container_release_proof.json').write_text(json.dumps(proofs, ensure_ascii=False, indent=2) + '\n', 'utf-8')
if __name__ == '__main__':
    main()
