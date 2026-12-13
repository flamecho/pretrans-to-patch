"""Independent pure-text reader matching this title's audited field boundary rules."""
from __future__ import annotations
import re
from build_translation_audit import TAG_RE, ATTR_RE, VISIBLE_ATTRIBUTES

def parse(raw):
    output, spans, offset = ([], [], 0)

    def add(kind, source, locations):
        if source.strip():
            output.append({'kind': kind, 'source': source, 'spans': locations})

    def flush():
        if spans:
            add('body', ''.join((raw[a:b] for a, b in spans)), spans.copy())
            spans.clear()
    for full_line in raw.splitlines(keepends=True):
        line = full_line.rstrip('\r\n')
        native = line.split('//', 1)[0]
        if native.lstrip(' \t').startswith('＠'):
            start = offset + native.index('＠') + 1
            add('nameplate', raw[start:offset + len(native)].strip(), [[start, offset + len(native)]])
            offset += len(full_line)
            continue
        name_start = None
        for index, character in enumerate(native):
            if character == '＠' and (not any((match.start() <= index < match.end() for match in TAG_RE.finditer(native)))):
                name_start = index
                break
        full_native = native
        if name_start is not None:
            native = native[:name_start]
        cursor = 0
        for match in TAG_RE.finditer(native):
            if native[cursor:match.start()].strip():
                spans.append([offset + cursor, offset + match.start()])
            token = match.group()
            name = re.match('</?([\\w]+)', token)[1]
            closing = token.startswith('</')
            attrs = dict(ATTR_RE.findall(token))
            if name == 'pb' or (name == 'wait' and 'key' in attrs) or (name == 'select' and (not closing)) or (name == 'place' and (not closing)):
                flush()
            for attribute in ATTR_RE.finditer(token):
                if (name, attribute[1]) in VISIBLE_ATTRIBUTES:
                    start = offset + match.start() + attribute.start(2)
                    end = offset + match.start() + attribute.end(2)
                    add(f'attribute:{name}.{attribute[1]}', attribute[2], [[start, end]])
            cursor = match.end()
        if native[cursor:].strip():
            spans.append([offset + cursor, offset + len(native)])
        if name_start is not None:
            add('nameplate', full_native[name_start + 1:].strip(), [[offset + name_start + 1, offset + len(full_native)]])
        offset += len(full_line)
    flush()
    assert offset == len(raw)
    return output

def control_signature(raw):
    result = []
    for line in raw.splitlines():
        native = line.split('//', 1)[0]
        for match in TAG_RE.finditer(native):
            token = match.group()
            name = re.match('</?([\\w]+)', token)[1]
            for attribute in reversed(list(ATTR_RE.finditer(token))):
                if (name, attribute[1]) in VISIBLE_ATTRIBUTES:
                    token = token[:attribute.start(2)] + '{VISIBLE}' + token[attribute.end(2):]
            result.append(token)
    return result

def apply_edits(raw, edits):
    previous = len(raw) + 1
    for start, end, text in sorted(edits, reverse=True):
        assert 0 <= start <= end <= len(raw) and end <= previous, (start, end, previous)
        raw = raw[:start] + text + raw[end:]
        previous = start
    return raw
