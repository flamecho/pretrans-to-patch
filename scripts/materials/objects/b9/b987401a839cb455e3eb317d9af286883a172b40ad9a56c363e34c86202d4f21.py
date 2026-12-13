# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""純正優男Sweet&Bitter v1.2: packaged NW.js ZIP / native Tyrano parser.

Read the archive in place. Node executes only the bundled tokenizer with stubs,
never game code. Display semantics are verified in kag.tag.js and builder.ks.
"""
import argparse, collections, hashlib, html, json, math, re, subprocess, zipfile
from pathlib import Path
VERSION = '1.0'
TITLE = '[PC-JP]純正優男Sweet&Bitter'
PREFIX = 'data/scenario/'
ORDER = ['sw_prologue.ks', 'satuki.ks', 'satuki_next.ks', 'ryosuke.ks', 'ryosuke_next.ks', 'orito.ks', 'orito_next.ks', 'bt_prologue.ks', 'shio.ks', 'shio_next.ks', 'haruki.ks', 'haruki_next.ks', 'kyoya.ks', 'kyoya_next.ks']
DEFAULTS = {'f.mogami': '最上', 'f.orine': '織音', 'f.sname': '最上織音', 'f.asumi': '亜純', 'f.kyoko': '響子', 'f.bname': '亜純響子', 'f.norito': '最上織人', 'f.nkyoya': '亜純響也', 'f.adana': 'ゴリネ'}
NODE_CODE = "\nconst fs=require('fs'),vm=require('vm'),input=JSON.parse(fs.readFileSync(0,'utf8'));\nglobal.tyrano={plugin:{kag:{}}};\nglobal.$={trim:x=>x==null?'':String(x).trim(),replaceAll:(s,a,b)=>String(s).split(a).join(b),lang:x=>x};\nconst warnings=[];global.alert=x=>warnings.push(x);\nvm.runInThisContext(input.parser);\nconst result={};\nfor(const [name,text] of Object.entries(input.scripts)){\n const p=Object.create(tyrano.plugin.kag.parser);p.flag_script=false;p.deep_if=0;p.kag={warning:x=>warnings.push(x)};\n result[name]=p.parseScenario(text);\n}\nprocess.stdout.write(JSON.stringify({tokens:result,warnings}));\n"

def tokenize(game, node):
    with zipfile.ZipFile(game) as z:
        names = z.namelist()
        parser = z.read('tyrano/plugins/kag/kag.parser.js')
        scripts = {n: z.read(n).decode('utf-8-sig') for n in names if n.endswith('.ks')}
        engine = {n: z.read(n).decode('utf-8-sig') for n in ('tyrano/plugins/kag/kag.tag.js', 'tyrano/plugins/kag/kag.tag_ext.js', 'data/system/Config.tjs', 'data/scenario/system/builder.ks', 'data/scenario/system/message_window.ks')}
        assert 'this.kag.stat.flag_ref_page=true' in engine['tyrano/plugins/kag/kag.tag.js']
        assert 'tag.l={cw:true' in engine['tyrano/plugins/kag/kag.tag.js']
        assert 'margint=520 marginl=50 marginr=50 marginb=10' in engine['data/scenario/system/message_window.ks']
        assert ';defaultFontSize=24' in engine['data/system/Config.tjs']
        hashes = {n: hashlib.sha256(z.read(n)).hexdigest() for n in scripts}
        hashes.update({n: hashlib.sha256(z.read(n)).hexdigest() for n in engine})
        hashes['tyrano/plugins/kag/kag.parser.js'] = hashlib.sha256(parser).hexdigest()
        inventory = collections.Counter((Path(n).suffix.lower() for n in names if not n.endswith('/')))
    result = subprocess.run([str(node), '-e', NODE_CODE], input=json.dumps({'parser': parser.decode('utf-8-sig'), 'scripts': scripts}, ensure_ascii=False), text=True, encoding='utf-8', capture_output=True, check=True)
    data = json.loads(result.stdout)
    assert not data['warnings'], data['warnings']
    return (data['tokens'], hashes, inventory)

def value(s):
    if s.startswith('&'):
        assert s[1:] in DEFAULTS, s
        return DEFAULTS[s[1:]]
    return s

def display(groups):
    out = []
    for name, text, wrap in groups:
        if not text:
            continue
        if not name:
            out.append(text)
        elif not wrap:
            out.append(name + text)
        else:
            out.append(name + '「' + text + '」')
    return ''.join(out)

def grouped(chunks, wrappers=None):
    result = []
    for name, s, source in chunks:
        wrap = wrappers[source] if wrappers is not None else None
        if result and result[-1][0] == name and (result[-1][2] == wrap):
            result[-1][1] += s
        else:
            result.append([name, s, wrap])
    if wrappers is None:
        for group in result:
            group[2] = not group[1].startswith(('「', '『', '（', '('))
    return result

class Extractor:

    def __init__(self, tokens):
        self.tokens = tokens
        self.rows = []
        self.mapping = []
        self.pages = []
        self.count = collections.Counter()
        self.sources = {}
        self.files = {}
        self.buf = []
        self.parts = []
        self.layout = []
        self.name = ''
        self.pageid = 0
        self.conditional_stack = []
        self.max_display_lines = 0
        self.max_display_source = ''
        self.excluded = []
        self.names = collections.Counter()
        self.refs = set()
        self.page_reasons = collections.Counter()

    def add(self, s, source, kind='text'):
        assert source not in self.sources, source
        self.sources[source] = kind
        self.count['source_' + kind] += 1
        if not s:
            return
        assert '\n' not in s and '\r' not in s, (source, s)
        self.buf.append((self.name, s, source))
        self.layout.append(s)

    def segment(self, reason):
        self.count['wait_' + reason] += 1
        if self.buf:
            self.parts.append(self.buf)
            self.buf = []
        else:
            self.count['empty_' + reason] += 1

    def emit(self, text, sources, kind):
        assert text and '\r' not in text and ('\n' not in text)
        self.rows.append(text)
        self.mapping.append({'line': len(self.rows), 'kind': kind, 'page': self.pageid, 'sources': sources})
        self.count[kind] += 1

    def page(self, reason):
        if self.buf:
            self.segment('automatic')
        if not self.parts:
            self.layout = []
            return
        self.pageid += 1
        self.page_reasons[reason] += 1
        raw = ''.join(self.layout)
        display_lines = sum((max(1, math.ceil(len(s) / 32)) for s in raw.split('\n')))
        if display_lines > self.max_display_lines:
            self.max_display_lines = display_lines
            self.max_display_source = self.parts[0][0][2]
        assert (display_lines + 2) * 32 < 512, (self.parts, display_lines)
        chunks = [x for part in self.parts for x in part]
        wrappers = {}
        begin = 0
        while begin < len(chunks):
            end = begin + 1
            while end < len(chunks) and chunks[end][0] == chunks[begin][0]:
                end += 1
            raw_group = ''.join((x[1] for x in chunks[begin:end]))
            wrap = not raw_group.startswith(('「', '『', '（', '('))
            for x in chunks[begin:end]:
                wrappers[x[2]] = wrap
            begin = end
        seg_lines = []
        for chunks in self.parts:
            seg_lines.append(len(self.rows) + 1)
            self.emit(display(grouped(chunks, wrappers)), [x[2] for x in chunks], 'segment')
        if len(self.parts) > 1:
            chunks = [x for part in self.parts for x in part]
            merged = display(grouped(chunks))
            self.emit(merged, [x[2] for x in chunks], 'merged')
            self.pages.append({'segments': seg_lines, 'merged': len(self.rows), 'source': chunks[0][2], 'merged_text': merged})
        self.parts = []
        self.layout = []

    def standalone(self, s, source, kind):
        self.page(kind)
        self.pageid += 1
        assert source not in self.sources
        self.sources[source] = kind
        self.count['source_' + kind] += 1
        self.emit(s, [source], kind)

    def process(self, n):
        self.name = ''
        a = self.tokens[n]['array_s']
        script = False
        macro = False
        start = len(self.rows)
        for i, t in enumerate(a):
            tag = t['name']
            pm = t['pm']
            source = f"{n}:{t.get('line', pm.get('line', 0)) + 1}:{i}"
            if tag == 'iscript':
                script = True
                continue
            if tag == 'endscript':
                script = False
                continue
            if tag == 'macro':
                macro = True
                continue
            if tag == 'endmacro':
                macro = False
                continue
            if script or macro:
                if tag == 'text':
                    self.sources[source] = 'script_code'
                    self.count['source_script_code'] += 1
                continue
            if tag == 'if':
                if pm['exp'] == "f.orine=='織音'":
                    self.conditional_stack.append(True)
                else:
                    self.conditional_stack.append(None)
                continue
            if tag == 'else':
                assert self.conditional_stack
                if self.conditional_stack[-1] is not None:
                    self.conditional_stack[-1] = not self.conditional_stack[-1]
                continue
            if tag == 'endif':
                self.conditional_stack.pop()
                continue
            if False in self.conditional_stack:
                continue
            if tag == 'text':
                self.add(t['val'], source)
                continue
            if tag == 'emb':
                self.add(DEFAULTS[pm['exp']], source, 'emb')
                continue
            if tag == 'chara_ptext':
                self.name = value(pm['name'])
                self.names[self.name] += 1
                self.count['source_name'] += 1
                continue
            if tag == 'ruby':
                self.count['ruby'] += 1
                continue
            if tag in ('p', 'l'):
                self.segment(tag)
                if tag == 'p':
                    self.page(tag)
                continue
            if tag == 'r':
                self.layout.append('\n')
                self.count['r'] += 1
                continue
            if tag in ('cm', 'ct', 'er', 'tb_clear_images'):
                self.page(tag)
                continue
            if tag == 'glink':
                self.standalone(html.unescape(value(pm['text'])), source, 'choice')
                continue
            if tag in ('tb_ptext_show', 'ptext', 'mtext'):
                if pm.get('text') == 'CHARACTER&nbsp;SELECT':
                    self.excluded.append({'source': source, 'kind': 'character_select_ui', 'text': pm['text']})
                    continue
                assert tag == 'tb_ptext_show', t
                assert pm['text'].startswith(('―Story&nbsp;', '―約１時間後')), t
                self.standalone(html.unescape(pm['text']), source, 'title')
                continue
            if tag in ('_tb_system_call', 'call'):
                dest = pm.get('storage', '')
                self.refs.add(dest)
                assert dest.startswith('system/'), t
                body = self.tokens[PREFIX + dest]['array_s']
                assert all((x['name'] in ('preload', 'return', 'hidemenubutton') for x in body)), dest
                continue
            if tag in ('jump', 's', 'label'):
                if tag == 's':
                    self.page('choice_stop')
                if tag == 'jump':
                    if not pm.get('cond'):
                        assert not self.buf and (not self.parts), (source, tag, self.buf, self.parts)
                    storage = pm.get('storage', '') or n.removeprefix(PREFIX)
                    assert PREFIX + storage in self.tokens, (source, storage)
                    target = pm.get('target', '').lstrip('*')
                    if target:
                        assert target in self.tokens[PREFIX + storage]['map_label'], (source, target)
                    self.refs.add(storage)
                continue
            if tag in ('eval', 'tb_eval'):
                if 'f.adana=' in pm.get('exp', ''):
                    assert pm['exp'] == "f.adana='ゴリネ'", t
                continue
            assert tag in {'tb_start_tyrano_code', '_tb_end_tyrano_code', 'tb_start_text', '_tb_end_text', 'tb_keyconfig', 'bg', 'mask', 'mask_off', 'wait', 'playbgm', 'stopbgm', 'playse', 'stopse', 'quake', 'tb_show_message_window', 'tb_hide_message_window', 'tb_ptext_hide', 'tb_image_show', 'tb_image_hide', 'chara_show', 'chara_hide', 'chara_hide_all', 'chara_mod', 'chara_move', 'button'}, (source, t)
        self.page('eof')
        assert not self.conditional_stack, n
        self.files[n] = {'tokens': len(a), 'rows': len(self.rows) - start}

    def run(self):
        for f in ORDER:
            self.process(PREFIX + f)
        for n, x in self.tokens.items():
            if n in self.files:
                continue
            script = False
            macro = False
            c = collections.Counter()
            for i, t in enumerate(x['array_s']):
                tag = t['name']
                if tag == 'iscript':
                    script = True
                if tag == 'endscript':
                    script = False
                if tag == 'macro':
                    macro = True
                if tag == 'endmacro':
                    macro = False
                if tag == 'text':
                    source = f"{n}:{t.get('line', 0) + 1}:{i}"
                    kind = 'script_code' if script else 'macro_definition' if macro else 'config_preview'
                    if kind == 'config_preview':
                        assert n == PREFIX + 'config.ks', (source, t)
                    c[kind] += 1
            self.excluded.append({'file': n, 'tokens': len(x['array_s']), 'text_kinds': dict(c), 'reason': 'system/config/name-entry/CG-viewer; no unique scenario text'})
        assert len(self.rows) == self.count['segment'] + self.count['merged'] + self.count['choice'] + self.count['title']

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('game', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--node', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_4611488D6B9D', 'input/node.exe')))
    ap.add_argument('--audit-dir', type=Path)
    args = ap.parse_args()
    tokens, hashes, inventory = tokenize(args.game, args.node)
    assert hashes['tyrano/plugins/kag/kag.parser.js'] == 'c48ab15b06a2ab44e5dcc435f9122d18ed07a7b1cd4da4629a0c7f67f20f6ad0', 'unsupported parser build'
    assert hashes['tyrano/plugins/kag/kag.tag.js'] == 'f0d7f87028950ef747ddf5571342788952a83805af0a6802b3f04c53e4754336', 'unsupported display build'
    for f, keys, brother in [('first_s.ks', ['f.mogami', 'f.orine'], '織人'), ('first_b.ks', ['f.asumi', 'f.kyoko'], '響也')]:
        assignments = {t['pm'].get('exp', '') for t in tokens[PREFIX + f]['array_s'] if t['name'] in ('eval', 'tb_eval')}
        for key in keys:
            assert key + "='" + DEFAULTS[key] + "'" in assignments, (f, key)
        assert 'f.brname="' + brother + '"' in assignments, (f, brother)
    ex = Extractor(tokens)
    ex.run()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write(''.join((s + '\n' for s in ex.rows)))
    summary = {'title': TITLE, 'version': VERSION, 'rows': len(ex.rows), 'count': dict(ex.count), 'pages': ex.pageid, 'max_display_lines': ex.max_display_lines, 'max_display_source': ex.max_display_source, 'files': ex.files, 'excluded': ex.excluded, 'names': dict(ex.names), 'hashes': hashes, 'archive_inventory': dict(inventory), 'defaults': DEFAULTS, 'page_reasons': dict(ex.page_reasons)}
    if args.audit_dir:
        args.audit_dir.mkdir(parents=True, exist_ok=True)
        for name, data in [('summary.json', summary), ('layout.json', {'pages': ex.pages}), ('tokens.json', tokens)]:
            (args.audit_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        with (args.audit_dir / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for row, src in zip(ex.rows, ex.mapping):
                f.write(json.dumps({**src, 'text': row}, ensure_ascii=False) + '\n')
    print(json.dumps({k: summary[k] for k in ('rows', 'count', 'pages', 'max_display_lines', 'max_display_source')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
