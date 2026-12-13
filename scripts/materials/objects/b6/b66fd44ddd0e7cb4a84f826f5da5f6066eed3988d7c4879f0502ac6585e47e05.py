# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""シノビハリセンボ・秘 v1.1: NW.js ZIP, native Tyrano tokens and click pages.

Read the executable's appended ZIP in place. Only the packaged tokenizer runs
in an isolated Node VM; scenario JavaScript never executes. Keep source order
within each story file, including every choice branch and both afterstories.
"""
import argparse
import collections
import hashlib
import json
import math
import re
import subprocess
import zipfile
from pathlib import Path
VERSION = '1.0'
TITLE = '[PC-JP]シノビハリセンボ・秘'
PREFIX = 'data/scenario/'
ORDER = ['scene1.ks', 'scene2.ks', 'end_f.ks', 'after_f.ks', 'end_t.ks', 'after_t.ks']
DEFAULTS = {'f.name': 'ほむら', 'f.name2': '四月朔日'}
EXPECTED = {'tyrano/plugins/kag/kag.parser.js': 'c48ab15b06a2ab44e5dcc435f9122d18ed07a7b1cd4da4629a0c7f67f20f6ad0', 'tyrano/plugins/kag/kag.tag.js': 'f0d7f87028950ef747ddf5571342788952a83805af0a6802b3f04c53e4754336', 'tyrano/plugins/kag/kag.tag_ext.js': '56dadac4268a275f0fb2ddb3ca6ad2fccc07a1e650e7c44a59161cfb0aaa57c3', 'tyrano/plugins/kag/kag.tag_system.js': 'dfc6e298fc51abbd08d00b2072c0d32d5530a9946517dfd02ba06069572ea3bc', 'data/system/Config.tjs': '8630446df971a9e5c088e360ce0edfc0bb767b367c363851026ca888b7d501b7', 'data/scenario/system/builder.ks': 'a36f7a2e9863ccd77060e3f15068e670d077b3812773bae87cc9c65dad5c8070', 'data/scenario/system/message_window.ks': '8fd4f59f6532939e7cbcfa349791994eed30c7f1021b7a6784a1fbeb635d6bd0', 'data/scenario/system/chara_define.ks': '187556c9f432f84bde5b998355aa5f0e4cec50797e46b6c593f076a1a387154b'}
NODE_CODE = "\nconst fs=require('fs'),vm=require('vm'),input=JSON.parse(fs.readFileSync(0,'utf8'));\nconst warnings=[],context=vm.createContext({tyrano:{plugin:{kag:{}}},\n $:{trim:x=>x==null?'':String(x).trim(),replaceAll:(s,a,b)=>String(s).split(a).join(b),lang:x=>x},\n alert:x=>warnings.push(x)});\nvm.runInContext(input.parser,context,{timeout:10000});\nconst tokens={};\nfor(const [name,text] of Object.entries(input.scripts)){\n const p=Object.create(context.tyrano.plugin.kag.parser);\n p.flag_script=false;p.deep_if=0;p.kag={warning:x=>warnings.push(x)};\n tokens[name]=p.parseScenario(text);\n}\nconst config=context.tyrano.plugin.kag.parser.compileConfig(input.config);\nprocess.stdout.write(JSON.stringify({tokens,config,warnings}));\n"

def tokenize(game, node):
    with zipfile.ZipFile(game) as z:
        names = z.namelist()
        assert len(names) == len(set(names)), 'duplicate archive members'
        scripts = {n: z.read(n).decode('utf-8-sig') for n in names if n.endswith('.ks')}
        hashes = {n: hashlib.sha256(z.read(n)).hexdigest() for n in set(scripts) | set(EXPECTED)}
        for name, digest in EXPECTED.items():
            assert hashes[name] == digest, ('unverified engine/configuration', name, hashes[name])
        inp = {'parser': z.read('tyrano/plugins/kag/kag.parser.js').decode('utf-8-sig'), 'scripts': scripts, 'config': z.read('data/system/Config.tjs').decode('utf-8-sig')}
        inventory = collections.Counter((Path(n).suffix.lower() for n in names if not n.endswith('/')))
        assert len(scripts) == 34, 'recheck scenario scope'
    proc = subprocess.run([str(node), '-e', NODE_CODE], input=json.dumps(inp, ensure_ascii=False), text=True, encoding='utf-8', capture_output=True, check=True)
    data = json.loads(proc.stdout)
    assert not data['warnings'], data['warnings']
    assert data['config']['game_version'] == '1.1'
    for name in ('name.ks', 'name_g.ks'):
        assignments = {t['pm'].get('exp', '').replace('\\"', '"') for t in data['tokens'][PREFIX + name]['array_s'] if t['name'] == 'eval'}
        for key, val in DEFAULTS.items():
            assert key + '="' + val + '"' in assignments, (name, key, assignments)
    return (data['tokens'], hashes, dict(inventory))

def value(s):
    if s.startswith('&'):
        return DEFAULTS[s[1:].strip()]
    return s

def grouped(chunks, wrappers=None):
    result = []
    for name, text, source in chunks:
        wrap = wrappers[source] if wrappers is not None else None
        if result and result[-1][0] == name and (result[-1][2] == wrap):
            result[-1][1] += text
        else:
            result.append([name, text, wrap])
    if wrappers is None:
        for group in result:
            group[2] = not group[1].startswith(('「', '『', '（', '('))
    return result

def display(groups):
    return ''.join((text if not name else name + '「' + text + '」' if wrap else name + text for name, text, wrap in groups))

class Extractor:

    def __init__(self, tokens):
        self.tokens = tokens
        self.rows = []
        self.mapping = []
        self.pages = []
        self.sources = {}
        self.files = {}
        self.buf = []
        self.parts = []
        self.layout = []
        self.name = ''
        self.pageid = 0
        self.count = collections.Counter()
        self.names = collections.Counter()
        self.page_reasons = collections.Counter()
        self.excluded = []
        self.refs = set()
        self.max_lines = 0
        self.max_source = ''
        self.max_layout = ''

    def add(self, text, source, kind='text'):
        assert source not in self.sources, source
        assert text and '\n' not in text and ('\r' not in text)
        assert not re.search('[<>&\\\\\\x00-\\x1f\\ue000-\\uf8ff\\ufffd]', text), (source, text)
        self.sources[source] = kind
        self.count['source_' + kind] += 1
        self.buf.append((self.name, text, source))
        self.layout.append(text)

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
        bound = sum((max(1, math.ceil(len(s) / 30)) for s in raw.split('\n')))
        assert bound * 28 + 16 < 512, ('auto-return capacity needs verification', self.parts)
        if bound > self.max_lines:
            self.max_lines = bound
            self.max_source = self.parts[0][0][2]
            self.max_layout = raw
        chunks = [x for part in self.parts for x in part]
        wrappers = {}
        begin = 0
        while begin < len(chunks):
            end = begin + 1
            while end < len(chunks) and chunks[end][0] == chunks[begin][0]:
                end += 1
            wrap = not ''.join((x[1] for x in chunks[begin:end])).startswith(('「', '『', '（', '('))
            for x in chunks[begin:end]:
                wrappers[x[2]] = wrap
            begin = end
        seg_lines = []
        for part in self.parts:
            seg_lines.append(len(self.rows) + 1)
            self.emit(display(grouped(part, wrappers)), [x[2] for x in part], 'segment')
        if len(self.parts) > 1:
            merged = display(grouped(chunks))
            self.emit(merged, [x[2] for x in chunks], 'merged')
            self.pages.append({'segments': seg_lines, 'merged': len(self.rows), 'source': chunks[0][2], 'merged_text': merged})
        self.parts = []
        self.layout = []

    def process(self, name):
        self.name = ''
        arr = self.tokens[name]['array_s']
        start = len(self.rows)
        for i, t in enumerate(arr):
            tag = t['name']
            pm = t['pm']
            source = f"{name}:{t.get('line', pm.get('line', 0)) + 1}:{i}"
            if tag == 'text':
                self.add(t['val'], source)
                continue
            if tag == 'emb':
                self.add(DEFAULTS[pm['exp'].strip()], source, 'emb')
                continue
            if tag == 'chara_ptext':
                self.name = value(pm['name'])
                self.names[self.name] += 1
                self.count['source_name'] += 1
                continue
            if tag in ('l', 'p'):
                self.segment(tag)
                if tag == 'p':
                    self.page('p')
                continue
            if tag == 'r':
                self.layout.append('\n')
                self.count['r'] += 1
                continue
            if tag in ('cm', 'ct', 'er'):
                self.page(tag)
                continue
            if tag == 'glink':
                self.page('choice')
                self.pageid += 1
                self.sources[source] = 'choice'
                self.count['source_choice'] += 1
                self.emit(pm['text'], [source], 'choice')
                continue
            if tag == 's':
                assert not self.buf and (not self.parts), (source, 'unsubmitted choice prompt')
                continue
            if tag == 'jump':
                assert not self.buf and (not self.parts), (source, 'jump with pending text')
                continue
            if tag in ('_tb_system_call', 'call'):
                dest = PREFIX + pm['storage']
                body = self.tokens[dest]['array_s']
                assert all((x['name'] in ('preload', 'return', 'hidemenubutton') for x in body)), dest
                continue
            if tag == 'tb_ptext_show':
                assert pm['text'] == 'SHINOBI&nbsp;&nbsp;HARISENBO&nbsp;MARUHI', t
                assert any((x['pm'].get('storage') == 'default/staff.png' for x in arr[i + 1:i + 4]))
                self.count['excluded_credits_title'] += 1
                self.excluded.append({'source': source, 'text': pm['text'], 'reason': 'staff-roll heading'})
                continue
            if tag == 'ruby':
                self.count['ruby'] += 1
                continue
            if tag == 'font':
                assert pm.get('size', '22') == '22', t
                continue
            if tag == 'resetfont':
                continue
            assert tag in {'label', 'tb_eval', 'tb_start_tyrano_code', '_tb_end_tyrano_code', 'tb_show_message_window', 'tb_hide_message_window', 'tb_keyconfig', 'bg', 'tb_image_show', 'tb_image_hide', 'mask', 'mask_off', 'playbgm', 'stopbgm', 'playse', 'stopse', 'wait', 'quake', 'chara_show', 'chara_hide', 'chara_hide_all', 'chara_mod', 'chara_move', 'camera', 'reset_camera', 'wait_camera', 'wbgm', 'tb_chara_shake'}, (source, t)
        assert not self.buf and (not self.parts), (name, 'pending text at EOF')
        self.files[name] = {'tokens': len(arr), 'rows': len(self.rows) - start, 'texts': sum((t['name'] == 'text' for t in arr)), 'embs': sum((t['name'] == 'emb' for t in arr))}

    def run(self):
        for file in ORDER:
            self.process(PREFIX + file)
        scene1_text = {t['val'] for t in self.tokens[PREFIX + 'scene1.ks']['array_s'] if t['name'] == 'text'}
        total_text = 0
        excluded_text = 0
        for name, data in self.tokens.items():
            arr = data['array_s']
            total_text += sum((t['name'] == 'text' for t in arr))
            macro = False
            for t in arr:
                if t['name'] == 'macro':
                    macro = True
                if t['name'] == 'endmacro':
                    macro = False
                if macro:
                    continue
                pm = t['pm']
                dest = pm.get('storage', '')
                if dest.endswith('.ks'):
                    assert PREFIX + dest in self.tokens, (name, t)
                    if t['name'] in ('jump', 'call', 'glink', 'button'):
                        self.refs.add(dest)
                        target = pm.get('target', '').lstrip('*')
                        if target:
                            assert target in self.tokens[PREFIX + dest]['map_label'], (name, t)
            if name in self.files:
                continue
            script = False
            macro = False
            c = collections.Counter()
            for i, t in enumerate(arr):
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
                    kind = 'script_code' if script else 'macro_definition' if macro else 'setting_sample' if name == PREFIX + 'config.ks' else 'editor_preview'
                    if kind == 'editor_preview':
                        assert name == PREFIX + '_preview.ks', (name, t)
                        assert t['val'] in scene1_text, (name, 'unique preview text', t)
                    c[kind] += 1
                    excluded_text += 1
            self.excluded.append({'file': name, 'tokens': len(arr), 'text_kinds': dict(c), 'reason': 'system, menu, name-entry, settings, gallery or editor preview'})
        assert '_preview.ks' not in self.refs, 'preview is reachable; recheck scope'
        assert total_text == self.count['source_text'] + excluded_text
        self.count['all_text_tokens'] = total_text
        self.count['excluded_text_tokens'] = excluded_text
        assert len(self.rows) == self.count['segment'] + self.count['merged'] + self.count['choice']

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('game', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--node', type=Path, default=Path(__import__('os').environ.get('PRETRANS_PATH_4611488D6B9D', 'input/node.exe')))
    ap.add_argument('--audit-dir', type=Path)
    args = ap.parse_args()
    tokens, hashes, inventory = tokenize(args.game, args.node)
    ex = Extractor(tokens)
    ex.run()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write(''.join((s + '\n' for s in ex.rows)))
    summary = {'title': TITLE, 'version': VERSION, 'game_version': '1.1', 'rows': len(ex.rows), 'count': dict(ex.count), 'pages': ex.pageid, 'files': ex.files, 'names': dict(ex.names), 'page_reasons': dict(ex.page_reasons), 'excluded': ex.excluded, 'defaults': DEFAULTS, 'max_lines_bound': ex.max_lines, 'max_source': ex.max_source, 'max_layout': ex.max_layout, 'hashes': hashes, 'archive_inventory': inventory, 'source_sha256': hashlib.sha256(args.game.read_bytes()).hexdigest()}
    if args.audit_dir:
        args.audit_dir.mkdir(parents=True, exist_ok=True)
        for name, data in [('summary.json', summary), ('layout.json', {'pages': ex.pages}), ('tokens.json', tokens)]:
            (args.audit_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (args.audit_dir / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for row, src in zip(ex.rows, ex.mapping):
                f.write(json.dumps({**src, 'text': row}, ensure_ascii=False) + '\n')
    print(json.dumps({k: summary[k] for k in ('rows', 'count', 'pages', 'names', 'max_lines_bound', 'max_source', 'max_layout', 'source_sha256')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
