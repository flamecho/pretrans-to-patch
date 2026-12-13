# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[JP]Seiyuu Danshi! 文本抽取驱动（Ren'Py 7.2.2）

用法：python tools/seiyuu_extract.py <game_dir> <out_txt>
"""
import sys
import re
from pathlib import Path
sys.path.insert(0, __import__('os').environ.get('PRETRANS_PATH_604CD7317E62', 'input/tools'))
import renpy_text as R
CARRIERS = {'add_message': 2, 'add_tweet': 1}
PURE_VARS = ('line',)
INTERP = {'name': 'Haato'}
EXCLUDE_FILES = {'testing.rpy'}
SKIP_LABELS = ('cheat_dirtytalk', 'cheat_foreplaymode', 'backtoselection')

def main():
    game = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    files = sorted((p for p in game.rglob('*.rpy') if 'tl' not in p.parts and p.name not in EXCLUDE_FILES))
    chars = set()
    for f in files:
        s = f.read_text(encoding='utf-8-sig', errors='replace')
        for m in re.finditer('^\\s*define\\s+(\\w+)\\s*=\\s*Character\\(', s, re.M):
            chars.add(m.group(1))
    lines, stats, slots, unres_calls, p = R.extract(files, chars, INTERP, carriers=CARRIERS, pure_vars=PURE_VARS, skip_labels=SKIP_LABELS)
    bad = [x for x in lines if not x.strip()]
    out_path.write_text('\ufeff' + '\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    log = []
    log.append(f'files={len(files)} chars={len(chars)}')
    log.append(f'stmts={len(p.stmts)} dyn_unresolved={len(p.dyn_unresolved)}')
    log.append(f'stats={stats}')
    log.append(f'empty_lines={len(bad)}')
    log.append('slot_log=' + repr(sorted(slots.items(), key=lambda kv: -kv[1])))
    log.append('unresolved_calls:')
    for f, ln, txt in unres_calls:
        log.append(f'  {f}:{ln} {txt}')
    log.append('dyn_unresolved:')
    for loc, txt in p.dyn_unresolved:
        log.append(f'  {loc} {txt}')
    text = '\n'.join(log)
    Path('extract2.log').write_text(text + '\n', encoding='utf-8')
    print(text)
if __name__ == '__main__':
    main()
