# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import os
import re, sys
from pathlib import Path
from rl_decomp import decompress, read_toc, scenario
from rl_parse import parse_scenario
SKIP_SCENES = {1, 51, 52, 53, 300, 9999}
NAME_SUB = {'％Ａ': 'ルカ', '＊Ａ': 'ルカ'}
PRINT_RE = re.compile('###PRINT\\([^)]*\\)')
TAG_RE = re.compile('^【[^】]*】')

def unquote(b):
    return b.replace(b'"', b'')

def clean_text(t):
    t = unquote(t).decode('cp932')
    for k, v in NAME_SUB.items():
        t = t.replace(k, v)
    return t

def clean_line(t):
    t = TAG_RE.sub('', t)
    return t.rstrip()

def clean_opt(t):
    t = unquote(t).decode('cp932')
    t = PRINT_RE.sub('', t)
    for k, v in NAME_SUB.items():
        t = t.replace(k, v)
    return t.strip()

def extract_scene(sn, code, out, stats):
    seg = []
    frame = []

    def end_seg():
        nonlocal seg
        s = ''.join(seg)
        seg = []
        if s:
            frame.append(s)

    def flush():
        nonlocal frame
        end_seg()
        lines = [clean_line(s) for s in frame]
        lines = [s for s in lines if s]
        frame = []
        if not lines:
            return
        stats['frames'] += 1
        stats['segments'] += len(lines)
        if len(lines) > 1:
            stats['dual_frames'] += 1
            out.extend(lines)
            merged = ''.join(lines)
            out.append(merged)
            stats['merged'] += 1
            stats['dual_log'].append((sn, lines))
        else:
            out.append(lines[0])
    for kind, val in parse_scenario(code):
        if kind == 'text':
            t = clean_text(val)
            if t.startswith('ＳｅｅｎＥｎｄ'):
                continue
            seg.append(t)
            stats['text_chars'] += len(t)
        elif kind == 'func':
            mt, mo, op, ov, extra = val
            if (mt, mo) == (0, 3):
                if op in (201, 3):
                    stats['soft_breaks'] += 1
                elif op == 205:
                    end_seg()
                    stats['spause'] += 1
                elif op in (17, 151, 152, 210):
                    flush()
                elif op == 120:
                    stats['ruby'] += 1
        elif kind == 'select':
            flush()
            for o in val[4]['opts']:
                s = clean_opt(o)
                if s:
                    out.append(s)
                    stats['options'] += 1
    flush()

def main():
    seen = sys.argv[1] if len(sys.argv) > 1 else 'game/Seen.txt'
    d = open(seen, 'rb').read()
    out = []
    stats = dict(frames=0, segments=0, dual_frames=0, merged=0, options=0, text_chars=0, soft_breaks=0, spause=0, ruby=0, dual_log=[])
    for sn, (off, ln) in sorted(read_toc(d).items()):
        if sn in SKIP_SCENES:
            continue
        _, _, co, dl, cl, s = scenario(d, off, ln)
        code = decompress(s[co:co + cl], dl)
        assert len(code) == dl
        extract_scene(sn, code, out, stats)
    path = Path(os.environ.get('VNTRANS_HOME', os.getcwd())) / __import__('os').environ.get('PRETRANS_PATH_C14170551B21', 'input/[JP]Rosarium～繋がれた少年～.txt')
    with open(path, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(out) + '\n')
    print('lines', len(out))
    for k, v in stats.items():
        if k != 'dual_log':
            print(k, v)
    for sn, lines in stats['dual_log']:
        print('DUAL', sn, lines)
if __name__ == '__main__':
    main()
