# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Source-gated Hoshinagaru Tyrano 4.50 extraction, using its native tokenizer."""
import argparse, collections, hashlib, html, json, math, re, subprocess, zipfile
from pathlib import Path
NODE = "\nconst fs=require('fs'),vm=require('vm'),input=JSON.parse(fs.readFileSync(0,'utf8'));\nconst warnings=[],context=vm.createContext({tyrano:{plugin:{kag:{}}},\n $:{trim:x=>x==null?'':String(x).trim(),replaceAll:(s,a,b)=>String(s).split(a).join(b),lang:x=>x},\n alert:x=>warnings.push(x)});\nvm.runInContext(input.parser,context,{timeout:10000});\nconst tokens={};for(const [n,text] of Object.entries(input.scripts)){\n const p=Object.create(context.tyrano.plugin.kag.parser);p.flag_script=false;p.deep_if=0;p.kag={warning:x=>warnings.push(x)};tokens[n]=p.parseScenario(text);}\nprocess.stdout.write(JSON.stringify({tokens,config:context.tyrano.plugin.kag.parser.compileConfig(input.config),warnings}));\n"
SOURCE = '38bb82290ec52950bc3be55834289ac53764b6823a9090a8406a2178becdcd01'
PREFIX = 'data/scenario/'
STAGE = {'label', 'bg', 'chara_show', 'wait', 'tb_image_show', 'mask_off', 'tb_show_message_window', 'tb_start_text', '_tb_end_text', 'tb_image_hide', 'chara_mod', 'playbgm', 'tb_hide_message_window', 'playse', 'tb_cg', 'mask', 'stopbgm', 'chara_hide_all', 'free_layermode', 'stopse', 'camera', 'reset_camera', 'wait_camera', 'quake', 'layermode', 'chara_hide', 'layermode_movie', 'chara_move', 'delay', 'tb_start_tyrano_code', '_tb_end_tyrano_code', 'tb_chara_shake'}

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def write(p, t, encoding='utf-8'):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding=encoding, newline='\n') as f:
        f.write(t)

def save(p, v):
    write(p, json.dumps(v, ensure_ascii=False, indent=2) + '\n')

def tokenize(game, node):
    assert sha(game) == SOURCE, 'unreviewed source build'
    with zipfile.ZipFile(game) as z:
        ns = z.namelist()
        assert len(ns) == len(set(ns)) == 915
        scripts = {n: z.read(n).decode('utf-8-sig') for n in ns if n.endswith('.ks')}
        assert len(scripts) == 45
        inp = {'scripts': scripts, 'parser': z.read('tyrano/plugins/kag/kag.parser.js').decode('utf-8-sig'), 'config': z.read('data/system/Config.tjs').decode('utf-8-sig')}
    p = subprocess.run([str(node), '-e', NODE], input=json.dumps(inp, ensure_ascii=False), text=True, encoding='utf-8', capture_output=True, check=True)
    data = json.loads(p.stdout)
    assert not data['warnings']
    assert data['config']['global.config_version'] == '4.50'
    return (data['tokens'], data['config'])

def extract(tokens, config, out, audit):
    order = [PREFIX + f'scene{i}.ks' for i in range(1, 11)]
    rows = []
    stats = collections.Counter()
    files = {}
    name = ''
    font = 20
    buf = []
    screen = []
    maxbound = 0
    seen = set()
    refs = set()

    def clean(t):
        t = html.unescape(t)
        assert t.strip() and (not re.search('[<>\\\\\\x00-\\x1f\\ue000-\\uf8ff\\ufffd]', t)), t
        return t

    def emit(text, sources, kind):
        assert '\n' not in text and '\r' not in text
        rows.append({'line': len(rows) + 1, 'kind': kind, 'sources': sources, 'text': text})
        stats[kind] += 1

    def endscreen():
        if screen:
            emit(''.join((x[0] for x in screen)), [x[1] for x in screen], 'screen')
            screen.clear()
    for f in order:
        start = len(rows)
        arr = tokens[f]['array_s']
        for j, t in enumerate(arr):
            tag = t['name']
            pm = t['pm']
            src = f'{f}:{j}'
            stats['tag_' + tag] += 1
            if tag == 'text':
                endscreen()
                text = clean(t['val'])
                assert src not in seen
                seen.add(src)
                buf.append((name, text, src))
                stats['source_text'] += 1
            elif tag == 'p':
                if buf:
                    text = ''
                    last = None
                    for nm, txt, s in buf:
                        text += (nm if nm and nm != last else '') + txt
                        last = nm
                    bound = math.ceil(sum((len(v[1]) for v in buf)) / (27 if font == 25 else 34))
                    maxbound = max(maxbound, bound)
                    assert bound * (font + 8) + 8 < 202 * 0.8, ('auto-return bound', src, buf)
                    emit(text, [v[2] for v in buf], 'message')
                    buf.clear()
                else:
                    stats['empty_p'] += 1
            elif tag == 'chara_ptext':
                assert not pm['name'].startswith('&')
                name = pm['name']
                stats['names'] += bool(name)
            elif tag == 'font':
                font = int(pm['size'])
                assert font in (20, 25)
            elif tag == 'tb_ptext_show':
                assert not buf
                screen.append((clean(pm['text']), src))
                stats['source_screen_text'] += 1
            elif tag == 'tb_ptext_hide':
                endscreen()
            elif tag == '_tb_system_call':
                dest = PREFIX + pm['storage']
                assert all((x['name'] in ('preload', 'return', 'hidemenubutton') for x in tokens[dest]['array_s'])), dest
            elif tag == 'jump':
                assert not buf
                endscreen()
                dest = PREFIX + pm['storage']
                refs.add(dest)
                assert dest in tokens
                target = pm.get('target', '').lstrip('*')
                assert not target or target in tokens[dest]['map_label']
            elif tag == 'cm':
                assert not buf
            else:
                assert tag in STAGE, (src, t)
        assert not buf
        endscreen()
        files[f] = {'rows': len(rows) - start, 'tokens': len(arr)}
    assert all((f in refs for f in order[1:]))
    previews = [t['val'] for t in tokens[PREFIX + '_preview.ks']['array_s'] if t['name'] == 'text']
    assert previews == [t['val'] for t in tokens[order[0]]['array_s'] if t['name'] == 'text']
    excluded = []
    total = 0
    for f, v in tokens.items():
        texts = sum((t['name'] == 'text' for t in v['array_s']))
        total += texts
        if f in order:
            continue
        assert not texts or f in {PREFIX + 'config.ks', PREFIX + '_preview.ks', PREFIX + 'system/builder.ks', PREFIX + 'system/live2d.ks', PREFIX + 'system/tyrano.ks'}, ('unclassified text', f)
        if texts:
            excluded.append({'file': f, 'text_tokens': texts, 'reason': 'verified editor preview duplicate' if f.endswith('/_preview.ks') else 'settings preview / system macro or JavaScript'})
    assert total == stats['source_text'] + sum((v['text_tokens'] for v in excluded))
    assert stats['source_screen_text'] == 7 and stats['screen'] == 3
    write(out, '\n'.join((r['text'] for r in rows)) + '\n', 'utf-8-sig')
    summary = {'source': SOURCE, 'rows': len(rows), 'stats': dict(stats), 'files': files, 'excluded': excluded, 'all_text_tokens': total, 'max_lines_bound': maxbound, 'sha256': sha(out), 'unresolved': 0}
    save(audit / 'summary.json', summary)
    save(audit / 'rows.json', rows)
    print(json.dumps({k: v for k, v in summary.items() if k not in ('stats', 'files', 'excluded')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('game', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--node', type=Path, required=True)
    ap.add_argument('--audit-dir', type=Path, required=True)
    a = ap.parse_args()
    tokens, cfg = tokenize(a.game, a.node)
    extract(tokens, cfg, a.output, a.audit_dir)
