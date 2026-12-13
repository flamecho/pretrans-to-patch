# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import PurePosixPath
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xp3 import XP3

def selected_scenario(name):
    path = PurePosixPath(name)
    if path.parent.as_posix().lower() != 'scenario' or path.suffix.lower() != '.ks':
        return False
    stem = path.stem
    return stem == '00_03_special_call' or bool(re.match('^(?:0[1-9]|1\\d|2[01])(?:_|$)', stem))

def scenario_sort_key(name):
    path = PurePosixPath(name)
    if path.stem == '00_03_special_call':
        return (99, name)
    match = re.match('^(\\d+)', path.stem)
    return (int(match.group(1)) if match else 98, name)

def parse_tag(content):
    content = content.strip()
    match = re.match('([A-Za-z_][A-Za-z0-9_-]*)(.*)', content, re.S)
    if not match:
        return ('', {})
    name, rest = (match.group(1).lower(), match.group(2))
    attributes = {}
    pos = 0
    while pos < len(rest):
        while pos < len(rest) and rest[pos].isspace():
            pos += 1
        start = pos
        while pos < len(rest) and (not rest[pos].isspace()) and (rest[pos] != '='):
            pos += 1
        if start == pos:
            pos += 1
            continue
        key = rest[start:pos].lower()
        while pos < len(rest) and rest[pos].isspace():
            pos += 1
        if pos >= len(rest) or rest[pos] != '=':
            attributes[key] = True
            continue
        pos += 1
        while pos < len(rest) and rest[pos].isspace():
            pos += 1
        if pos < len(rest) and rest[pos] in '"\'':
            quote = rest[pos]
            pos += 1
            value = []
            while pos < len(rest):
                char = rest[pos]
                if char == '\\' and pos + 1 < len(rest):
                    value.append(rest[pos + 1])
                    pos += 2
                elif char == quote:
                    pos += 1
                    break
                else:
                    value.append(char)
                    pos += 1
            attributes[key] = ''.join(value)
        else:
            start = pos
            depth = 0
            quote = ''
            while pos < len(rest):
                char = rest[pos]
                if quote:
                    if char == quote:
                        quote = ''
                elif char in '"\'':
                    quote = char
                elif char in '([':
                    depth += 1
                elif char in ')]':
                    depth = max(0, depth - 1)
                elif char.isspace() and depth == 0:
                    break
                pos += 1
            attributes[key] = rest[start:pos]
    return (name, attributes)

class KAGExtractor:

    def __init__(self, source, name_value, dynamic_values, keep_unresolved):
        self.source = source
        self.name_value = name_value
        self.dynamic_values = dynamic_values
        self.keep_unresolved = keep_unresolved
        self.current_layer = 0
        self.input_mode = False
        self.in_link = False
        self.buffer = ''
        self.buffer_start = None
        self.buffer_end = None
        self.link_buffer = ''
        self.link_start = None
        self.link_end = None
        self.events = []
        self.rows = []
        self.page_count = 0
        self.multi_segment_pages = 0
        self.counts = Counter()
        self.resolved_dynamic = Counter()
        self.unresolved_dynamic = defaultdict(list)
        self.source_lines = 0

    def append_visible(self, text, line_number):
        if not text:
            return
        if self.in_link:
            if self.link_start is None:
                self.link_start = line_number
            self.link_end = line_number
            self.link_buffer += text
            return
        if self.current_layer not in {0, 2}:
            return
        if self.buffer_start is None:
            self.buffer_start = line_number
        self.buffer_end = line_number
        self.buffer += text

    def dynamic_text(self, expression, line_number):
        expression = str(expression).strip()
        if expression == 'f.name':
            self.resolved_dynamic[expression] += 1
            return self.name_value
        if expression in self.dynamic_values:
            self.resolved_dynamic[expression] += 1
            return self.dynamic_values[expression]
        self.unresolved_dynamic[expression].append({'source': self.source, 'line': line_number})
        if self.keep_unresolved:
            return f'[emb exp={expression}]'
        return ''

    def apply_tag(self, name, attributes, line_number):
        if not name:
            return
        if name == 'current' and 'layer' in attributes:
            value = str(attributes['layer'])
            match = re.search('message(\\d+)', value, re.I)
            if match:
                self.current_layer = int(match.group(1))
            return
        if name == 'edit':
            self.input_mode = True
            return
        if name == 'commit':
            self.input_mode = False
            return
        if name in {'emb', 'ch'}:
            if self.current_layer not in {0, 2} and (not self.in_link):
                return
            if name == 'emb':
                expression = attributes.get('exp', '')
                text = self.dynamic_text(expression, line_number)
            else:
                value = attributes.get('text', '')
                if isinstance(value, str) and value.startswith('&'):
                    text = self.dynamic_text(value[1:], line_number)
                else:
                    text = str(value) if value is not True else ''
            self.append_visible(text, line_number)
            self.counts[name] += 1
            return
        if name == 'link':
            if not self.input_mode and self.current_layer in {0, 2}:
                self.in_link = True
                self.link_start = line_number
                self.link_end = line_number
                self.link_buffer = ''
            return
        if name == 'endlink':
            if self.in_link:
                text = self.link_buffer
                if text.strip():
                    self.events.append({'kind': 'choice', 'text': text, 'start': self.link_start, 'end': self.link_end})
                    self.counts['choices'] += 1
                self.in_link = False
                self.link_buffer = ''
                self.link_start = None
                self.link_end = None
            return
        if name in {'l', 'waitclick', 's'}:
            self.flush_segment()
            self.counts[name] += 1
            return
        if name in {'p', 's_e'}:
            self.flush_page()
            self.counts['page_ends'] += 1
            return
        if name in {'er', 'cm', 'ct'}:
            self.flush_page()
            self.counts[name] += 1
            return
        if name in {'if', 'else', 'endif'}:
            self.flush_page()
            self.counts['condition_fences'] += 1

    def flush_segment(self):
        if self.buffer.strip():
            self.events.append({'kind': 'segment', 'text': self.buffer, 'start': self.buffer_start, 'end': self.buffer_end})
            self.counts['segments'] += 1
        self.buffer = ''
        self.buffer_start = None
        self.buffer_end = None

    def flush_page(self):
        self.flush_segment()
        if not self.events:
            return
        segments = [event for event in self.events if event['kind'] == 'segment']
        for event in self.events:
            self.rows.append({'text': event['text'], 'kind': event['kind'], 'source': f"{self.source}:{event['start']}-{event['end']}"})
        if len(segments) > 1:
            merged = ''.join((event['text'] for event in segments))
            self.rows.append({'text': merged, 'kind': 'merged_page', 'source': ';'.join((f"{self.source}:{event['start']}-{event['end']}" for event in segments))})
            self.multi_segment_pages += 1
        self.events = []
        self.page_count += 1

    def close_tag(self, line, pos):
        quote = ''
        round_depth = 0
        square_depth = 0
        while pos < len(line):
            char = line[pos]
            if quote:
                if char == '\\':
                    pos += 2
                    continue
                if char == quote:
                    quote = ''
            elif char in '"\'':
                quote = char
            elif char == '(':
                round_depth += 1
            elif char == ')':
                round_depth = max(0, round_depth - 1)
            elif char == '[':
                square_depth += 1
            elif char == ']':
                if square_depth == 0 and round_depth == 0:
                    return pos
                square_depth = max(0, square_depth - 1)
            pos += 1
        return -1

    def parse_text_line(self, line, line_number):
        pos = 0
        while pos < len(line):
            if line.startswith('[[', pos):
                self.append_visible('[', line_number)
                pos += 2
                continue
            if line[pos] != '[':
                end = line.find('[', pos)
                if end < 0:
                    end = len(line)
                self.append_visible(line[pos:end], line_number)
                pos = end
                continue
            end = self.close_tag(line, pos + 1)
            if end < 0:
                self.append_visible(line[pos:], line_number)
                break
            name, attributes = parse_tag(line[pos + 1:end])
            self.apply_tag(name, attributes, line_number)
            pos = end + 1

    def parse_command(self, line, line_number):
        name, attributes = parse_tag(line[1:])
        if not name:
            return
        if name == 'macro':
            self.counts['macro_blocks'] += 1
            return
        if name in {'emb', 'ch', 'link', 'endlink', 's_e', 'l', 'p', 'r', 's', 'er', 'cm', 'ct', 'waitclick', 'current', 'edit', 'commit', 'if', 'else', 'endif'}:
            self.apply_tag(name, attributes, line_number)

    def parse(self, text):
        inside_macro = False
        inside_script = False
        for line_number, raw_line in enumerate(text.splitlines(), 1):
            self.source_lines += 1
            line = raw_line.rstrip('\r')
            stripped = line.lstrip()
            if inside_macro:
                if re.match('@endmacro\\b', stripped, re.I):
                    inside_macro = False
                continue
            if inside_script:
                if re.match('@endscript\\b', stripped, re.I):
                    inside_script = False
                continue
            if not stripped or stripped.startswith(';'):
                continue
            if re.match('@macro\\b', stripped, re.I):
                inside_macro = True
                continue
            if re.match('@iscript\\b', stripped, re.I):
                inside_script = True
                continue
            if stripped.startswith('*'):
                self.flush_page()
                continue
            if stripped.startswith('@'):
                self.parse_command(stripped, line_number)
                continue
            continuation = line.rstrip().endswith('\\')
            if continuation:
                line = line.rstrip()[:-1]
            self.parse_text_line(line, line_number)
        self.flush_page()

def main():
    parser = argparse.ArgumentParser(description='Extract story text and choices from the KAG3 XP3 used by 魔女の遺言 (18禁版).')
    parser.add_argument('xp3')
    parser.add_argument('--output', required=True)
    parser.add_argument('--manifest')
    parser.add_argument('--name', default='メリアノ')
    parser.add_argument('--value', action='append', default=[], metavar='EXPR=TEXT')
    parser.add_argument('--keep-unresolved', action='store_true')
    args = parser.parse_args()
    dynamic_values = {}
    for item in args.value:
        if '=' not in item:
            parser.error(f'--value must be EXPR=TEXT: {item}')
        expression, value = item.split('=', 1)
        dynamic_values[expression.strip()] = value
    archive = XP3(args.xp3)
    sources = sorted((name for name in archive.files if selected_scenario(name)), key=scenario_sort_key)
    if not sources:
        raise SystemExit('no selected scenario/*.ks members found')
    rows = []
    manifests = []
    missing = defaultdict(list)
    totals = Counter()
    resolved = Counter()
    for source in sources:
        data = archive.read(source)
        expected = sum((segment[2] for segment in archive.files[source]))
        if len(data) != expected:
            raise SystemExit(f'XP3 segment length mismatch: {source}: got {len(data)}, expected {expected}')
        try:
            text = data.decode('cp932')
        except UnicodeDecodeError as error:
            raise SystemExit(f'CP932 decode error: {source}: byte {error.start}') from error
        extractor = KAGExtractor(source, args.name, dynamic_values, args.keep_unresolved)
        extractor.parse(text)
        rows.extend(extractor.rows)
        manifests.append({'source': source, 'source_lines': extractor.source_lines, 'pages': extractor.page_count, 'multi_segment_pages': extractor.multi_segment_pages, 'rows': len(extractor.rows), 'counts': dict(extractor.counts)})
        totals.update(extractor.counts)
        resolved.update(extractor.resolved_dynamic)
        for expression, locations in extractor.unresolved_dynamic.items():
            missing[expression].extend(locations)
    if missing and (not args.keep_unresolved):
        details = ', '.join((f'{key} ({len(locations)} uses)' for key, locations in sorted(missing.items())))
        raise SystemExit(f'unresolved dynamic values: {details}; supply --value or explicitly use --keep-unresolved')
    output_text = '\n'.join((row['text'] for row in rows if row['text'].strip())) + '\n'
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, 'w', encoding='utf-8-sig', newline='\n') as stream:
        stream.write(output_text)
    manifest = {'title': '魔女の遺言(18禁版)', 'engine': 'KiriKiri2 / KAG3', 'encoding': 'XP3 scripts: CP932; output: UTF-8 BOM, LF', 'name_value': args.name, 'included_sources': sources, 'excluded_policy': 'scenario system menus/help/gallery lists and demo presentation are not included; numbered story scenes/maps and the post-game character-call extra are included.', 'files': manifests, 'source_count': len(sources), 'row_count': sum((1 for row in rows if row['text'].strip())), 'page_count': sum((item['pages'] for item in manifests)), 'multi_segment_pages': sum((item['multi_segment_pages'] for item in manifests)), 'counts': dict(totals), 'resolved_dynamic': dict(resolved), 'unresolved_dynamic': {key: locations for key, locations in sorted(missing.items())}, 'rows': rows}
    if args.manifest:
        os.makedirs(os.path.dirname(os.path.abspath(args.manifest)), exist_ok=True)
        with open(args.manifest, 'w', encoding='utf-8', newline='\n') as stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    print(f"sources={len(sources)} rows={manifest['row_count']} pages={manifest['page_count']} multi_segment_pages={manifest['multi_segment_pages']}")
    print(f'resolved_dynamic={dict(resolved)}')
    print(f"unresolved_dynamic={{{', '.join((f'{key!r}: {len(value)}' for key, value in sorted(missing.items())))}}}")
    print(f'output={os.path.abspath(args.output)}')
    return 0
if __name__ == '__main__':
    sys.exit(main())
