# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import sys, os, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ks_kag_text import parse, read_ks, load_macros, macro_events, macro_texts, render
SKIP_OPTS = {'転校初日から始める', 'オープニングを見る'}

def main():
    scen = sys.argv[1] if len(sys.argv) > 1 else 'x/scenario'
    files = sorted((f for f in os.listdir(scen) if re.match('^chapter_', f)))
    macros = load_macros(scen)
    ev, mt = (macro_events(macros), macro_texts(macros))
    allpages, allopts = ([], [])
    dual_log = []
    for f in files:
        pages, opts, st = parse(read_ks(os.path.join(scen, f)), ev, macro_txt=mt)
        for i, p in enumerate(pages):
            if len(p) > 1:
                dual_log.append((f, i, p))
        allopts += [(pos + len(allpages), t) for pos, t in opts if t not in SKIP_OPTS]
        allpages += pages
    lines, multi = render(allpages, allopts, 'dual')
    lines = [l for l in lines if l.strip() != ']']
    out = Path(os.environ.get('VNTRANS_HOME', os.getcwd())) / __import__('os').environ.get('PRETRANS_PATH_DD13E1E1AA6F', 'input/[JP]RUSH×UP！.txt')
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as fh:
        fh.write('\n'.join(lines) + '\n')
    print('files', len(files), 'pages', len(allpages), 'segs', sum((len(p) for p in allpages)), 'multi', multi, 'opts', len(allopts), 'lines', len(lines))
    for f, i, p in dual_log:
        print('DUAL', f, i, [s[:40] for s in p])
if __name__ == '__main__':
    main()
