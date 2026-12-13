"""Extract Hotokenser using its bundled MainWindow free-line parser semantics."""
from pathlib import Path
from collections import Counter, defaultdict
import argparse
import hashlib
import json
import re
import zlib
WORK = Path(__file__).resolve().parent
TITLE = '[PC-JP]学園特救ホトケンサー'
ROOT = WORK / 'codex_verified_dec'
ATTR = re.compile('([^\\s=]+)\\s*=\\s*(?:"([^"\\n]*)"|\'([^\'\\n]*)\'|([^\\s]+))')

def read(name):
    return (ROOT / name).read_bytes().decode('cp932').replace('\r\n', '\n')

def attrs(inner):
    return {m[1]: next((v for v in m.groups()[1:] if v is not None)) for m in ATTR.finditer(inner)}

def tokenize(text):
    """KAG tag scan: quoted attribute values may contain closing brackets."""
    i = 0
    while i < len(text):
        if text.startswith('[[', i):
            yield ('text', '[')
            i += 2
        elif text[i] == '[':
            j, quote = (i + 1, None)
            while j < len(text):
                c = text[j]
                if quote:
                    if c == quote:
                        quote = None
                elif c in '"\'' and text[i:j].rstrip().endswith('='):
                    quote = c
                elif c == ']':
                    break
                j += 1
            assert j < len(text), ('Unclosed tag', text[i:])
            yield ('tag', text[i + 1:j])
            i = j + 1
        else:
            j = text.find('[', i)
            if j < 0:
                j = len(text)
            yield ('text', text[i:j])
            i = j

def load_macros():
    macros = {}
    text = read('scenario/macro.ks')
    current, body = (None, [])
    for number, line in enumerate(text.split('\n'), 1):
        if line.lstrip().startswith(';'):
            continue
        toks = [('tag', line.lstrip()[1:])] if line.lstrip().startswith('@') else tokenize(line)
        for kind, value in toks:
            name = value.split(None, 1)[0] if kind == 'tag' else ''
            if name == 'macro':
                assert current is None
                current, body = (attrs(value)['name'], [])
            elif name == 'endmacro':
                assert current is not None
                macros[current] = body
                current, body = (None, [])
            elif current is not None:
                body.append((kind, value, number))
        if current is not None:
            body.append(('eol', '', number))
    assert current is None
    return macros

class Extractor:

    def __init__(self, macros, defaults, graphic_names, handlers):
        self.macros, self.defaults = (macros, defaults)
        self.graphic_names, self.handlers = (graphic_names, handlers)
        self.lines, self.sources, self.pages = ([], [], [])
        self.tag_audit = defaultdict(lambda: {'count': 0, 'examples': [], 'kind': ''})
        self.counts = Counter()
        self.files = []
        self.unknown = []
        self.reset()

    def reset(self):
        self.empty, self.previous_empty, self.after_page = (True, True, True)
        self.after_name, self.command_line, self.name_mode = (False, False, 0)
        self.name_id = self.name_disp = self.speaker = ''
        self.segment, self.segment_sources, self.segments = ([], [], [])
        self.segment_speaker = None
        self.no_er = self.no_cr = False

    def emit(self, text, kind, sources):
        if not text:
            return
        assert '\n' not in text and '\r' not in text and ('�' not in text)
        self.lines.append(text)
        self.sources.append({'output': len(self.lines), 'kind': kind, 'sources': sources})
        self.counts[kind] += 1

    def flush_segment(self):
        if self.segment:
            self.segments.append({'text': ''.join(self.segment), 'name': self.speaker, 'sources': list(dict.fromkeys(self.segment_sources))})
            self.segment, self.segment_sources = ([], [])
            self.segment_speaker = None

    def flush_page(self, reason):
        self.flush_segment()
        if not self.segments:
            return
        indexes = []
        for s in self.segments:
            indexes.append(len(self.lines) + 1)
            self.emit(s['name'] + s['text'], 'segment', s['sources'])
        if len(self.segments) > 1:
            merged = ''
            last_name = None
            for s in self.segments:
                if s['name'] != last_name:
                    merged += s['name']
                    last_name = s['name']
                merged += s['text']
            sources = [p for s in self.segments for p in s['sources']]
            self.emit(merged, 'merged', list(dict.fromkeys(sources)))
            self.pages.append({'segments': indexes, 'merged': len(self.lines), 'merged_text': merged, 'source': sources[0], 'end': reason})
        self.counts['pages'] += 1
        self.segments = []

    def page_break(self, source):
        self.flush_page(source)
        self.empty, self.after_page, self.command_line = (True, True, False)
        self.name_id = self.name_disp = ''
        self.speaker = ''
        self.after_name = False
        self.no_er = False

    def empty_check(self):
        if self.after_page:
            self.after_page = False
        if not self.after_name and self.previous_empty:
            self.speaker = ''
            self.after_name = True

    def char(self, c, source):
        if self.name_mode:
            if c == '】':
                self.name_mode = 0
                self.speaker = self.name_disp or self.defaults.get(self.name_id, self.name_id)
                self.after_name = True
                self.counts['name_settings'] += 1
            elif self.name_mode == 1 and c == '/':
                self.name_mode = 2
            elif self.name_mode == 1:
                self.name_id += c
            else:
                self.name_disp += c
            return
        if self.empty:
            if c == '【':
                self.name_mode = 1
                self.name_id = self.name_disp = ''
                return
            self.empty_check()
        if c != '\t':
            if self.segment_speaker is None:
                self.segment_speaker = self.speaker
            assert self.segment_speaker == self.speaker, ('Name changed inside a click', source)
            self.segment.append(c)
            self.segment_sources.append(source)
        self.empty, self.after_page, self.after_name = (False, False, False)

    def text(self, text, source):
        for c in text:
            self.char(c, source)

    def eol(self, source):
        if self.no_cr:
            self.no_cr = False
            self.previous_empty, self.empty, self.command_line = (self.empty, True, False)
            return
        self.name_mode = 0
        if self.after_name:
            self.command_line = False
            return
        if self.empty:
            if not self.command_line:
                if not self.previous_empty:
                    self.previous_empty = self.empty
                    self.page_break(source)
                else:
                    self.previous_empty = self.empty
        else:
            self.previous_empty, self.empty = (self.empty, True)
        self.command_line = False

    def tag(self, inner, source, depth=0):
        assert depth < 20, ('Macro recursion', source, inner)
        name = inner.split(None, 1)[0]
        arguments = attrs(inner)
        audit = self.tag_audit[name]
        audit['count'] += 1
        if len(audit['examples']) < 2:
            audit['examples'].append({'source': source, 'tag': inner})
        if name in ('★紅翼', '★大鳥'):
            audit['kind'] = 'name macro'
            self.text(self.defaults[name], source)
            self.counts['name_macros'] += 1
            return
        if name in self.macros:
            audit['kind'] = 'macro'
            for kind, value, line in self.macros[name]:
                origin = source + f' -> macro.ks:{line}'
                if kind == 'tag':

                    def replace(m):
                        return arguments.get(m[1], m[2] or '')
                    value = re.sub('%([\\w★]+)(?:\\|([^\\s\\]]+))?', replace, value)
                    self.tag(value, origin, depth + 1)
                elif kind == 'text':
                    self.text(value, origin)
                else:
                    self.eol(origin)
            return
        separator = ',' if ',' in name else "'" if "'" in name else None
        if separator and name.index(separator) > 0:
            audit['kind'] = 'ruby base'
            self.text(name.split(separator, 1)[0], source)
            self.counts['ruby_tags'] += 1
            return
        if name in ('ch', 'hch', 'emb'):
            audit['kind'] = 'display text'
            if name == 'emb':
                assert arguments['exp'] in ('sf.name', 'sf.family'), (source, inner)
                value = self.defaults['★紅翼' if arguments['exp'] == 'sf.name' else '★大鳥']
            else:
                value = arguments['text']
            self.text(value, source)
            return
        if name == 'ruby':
            audit['kind'] = 'ruby annotation'
            self.empty_check() if self.empty else None
            self.empty, self.after_page, self.after_name = (False, False, False)
            return
        if name in ('r', 'l', 'p', 'nor', 'noer', 'nul'):
            audit['kind'] = 'text control'
            if name == 'l':
                self.flush_segment()
                self.counts['explicit_l'] += 1
            elif name == 'p':
                self.page_break(source)
            elif name == 'nor':
                self.no_cr = True
            elif name == 'noer':
                self.no_er = True
            elif name in ('r', 'nul'):
                if self.empty:
                    self.empty_check()
                self.empty, self.after_page, self.after_name = (False, False, False)
            return
        self.command_line = True
        if name == 'seladd':
            audit['kind'] = 'choice'
            self.flush_page(source)
            self.emit(arguments['text'], 'choice', [source])
        elif name == 'mseladd':
            audit['kind'] = 'image choice'
            self.counts['image_choices'] += 1
        elif name in ('ct', 'cm', 'er', 'clearlayers', 'select', 'mselect', 'initscene'):
            audit['kind'] = 'clear/control'
            self.flush_page(source)
            self.speaker = ''
        elif name == 'linemode':
            audit['kind'] = 'line configuration'
            assert arguments.get('mode') == 'free', (source, inner)
            self.empty, self.previous_empty, self.after_page = (True, True, True)
        elif name in self.handlers:
            audit['kind'] = 'engine command'
        elif name in self.graphic_names:
            audit['kind'] = 'resource/character command'
        else:
            audit['kind'] = 'unclassified'
            self.unknown.append((source, inner))

    def extract_file(self, name):
        self.reset()
        initial = len(self.lines)
        for number, line in enumerate(read(name).split('\n'), 1):
            source = f'{name}:{number}'
            line = line.lstrip('\t')
            stripped = line.lstrip(' \t')
            if stripped.startswith(';'):
                continue
            if stripped.startswith('*'):
                self.command_line = True
            elif stripped.startswith('@'):
                self.tag(stripped[1:], source)
            else:
                for kind, value in tokenize(line):
                    if kind == 'text':
                        self.text(value, source)
                    else:
                        self.tag(value, source)
            self.eol(source)
        assert not self.name_mode, name
        self.flush_page(name + ':EOF')
        self.files.append({'name': name, 'first': initial + 1, 'last': len(self.lines), 'rows': len(self.lines) - initial})

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inspect', action='store_true')
    args = ap.parse_args()
    audit = json.loads((WORK / 'codex_decryption_audit.json').read_text(encoding='utf8'))
    for e in audit['files']:
        data = (ROOT / e['name']).read_bytes()
        assert hashlib.sha256(data).hexdigest() == e['sha256']
        assert zlib.adler32(data) & 4294967295 == e['adler']
    configs = read('main/Config.tjs')
    defaults = {'★紅翼': re.search(';defaultName\\s*=\\s*"([^"\\n]+)"', configs)[1], '★大鳥': re.search(';defaultFamily\\s*=\\s*"([^"\\n]+)"', configs)[1]}
    files = [e['name'] for e in audit['files'] if e['name'].startswith('scenario/') and e['name'].endswith('.ks') and (e['name'] not in ('scenario/start.ks', 'scenario/macro.ks', 'scenario/0_main/99_aftered.ks'))]
    assert len(files) == 42
    graphic_names = set()
    for archive in ('data', 'fgimage'):
        for e in json.loads((WORK / f'codex_{archive}_index.json').read_text(encoding='utf8')):
            graphic_names.add(Path(e['name']).stem)
    for e in audit['files']:
        if e['name'].endswith(('.tjs', '.csv')):
            text = read(e['name'])
            graphic_names.update(re.findall('"([^"\\n]+)"\\s*=>', text))
    for e in audit['files']:
        if e['name'].endswith('.ks'):
            graphic_names.update(re.findall('\\[(?:layer|newlay)\\s+name\\s*=\\s*([^\\s\\]]+)', read(e['name'])))
    handlers = set()
    for e in audit['files']:
        if e['name'].endswith('.tjs'):
            text = read(e['name'])
            handlers.update(re.findall('(\\w+)\\s*:\\s*(?:function|[A-Za-z_][\\w.]*)', text))
            handlers.update(re.findall('"([^"\\n]+)"\\s*=>\\s*function', text))
            handlers.update(re.findall('function\\s+([\\w]+)\\s*\\(', text))
            handlers.update(re.findall('tagHandlers\\["([^"\\n]+)"\\]\\s*=', text))
            handlers.update(re.findall('addKagHandler\\("([^"\\n]+)"', text))
            handlers.update(re.findall('case\\s+"([^"\\n]+)"\\s*:', text))
    handlers.update(('if', 'else', 'elsif', 'endif', '*'))
    ex = Extractor(load_macros(), defaults, graphic_names, handlers)
    for f in files:
        ex.extract_file(f)
    out = {'title': TITLE, 'defaults': defaults, 'counts': dict(ex.counts), 'files': ex.files, 'tags': dict(ex.tag_audit), 'unknown': ex.unknown}
    (WORK / 'codex_extraction_audit.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf8', newline='\n')
    print('Rows', len(ex.lines), 'counts', dict(ex.counts), 'unknown', len(ex.unknown))
    print('Unknown examples', ex.unknown[:20])
    print('Sample', ex.lines[:12])
    if args.inspect or ex.unknown:
        return
    output = WORK.parent / '提取结果' / (TITLE + '.txt')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('\n'.join(ex.lines) + '\n', encoding='utf-8-sig', newline='\n')
    (WORK / 'codex_layout_map.json').write_text(json.dumps({'pages': ex.pages}, ensure_ascii=False, indent=2), encoding='utf8', newline='\n')
    (WORK / 'codex_source_map.json').write_text(json.dumps(ex.sources, ensure_ascii=False, separators=(',', ':')), encoding='utf8', newline='\n')
    print('Output', output)
if __name__ == '__main__':
    main()
