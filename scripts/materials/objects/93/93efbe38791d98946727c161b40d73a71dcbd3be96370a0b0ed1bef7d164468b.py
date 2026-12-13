# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
DEFAULT_SCRIPT_PREFIXES = ('Mz01_', 'Mz02_', 'Mz03_', 'Mz04_', 'Mz05_', 'MME_')
COMMAND = re.compile('^@@([A-Za-z0-9_]+)\\s*(\\{.*\\})?\\s*$')
HANGING_INDENT = '\u3000'
NON_VISIBLE_SOURCE_LINES = {'選択肢', '講義室へ移動 or 次のシーン（校門）へ'}
NON_VISIBLE_STANDALONE_PATTERNS = (re.compile('^／／'), re.compile('^[▼▲■]'), re.compile('^≪フリーイベント:'), re.compile('^→'), re.compile('^◆'), re.compile('^バリエーション会話：'), re.compile('^華園・.+部屋$'), re.compile('^[0-9０-９]+話(?:$|.)'), re.compile('^※.*※$'), re.compile('^[a-z]:', re.IGNORECASE), re.compile('^[\\-/=‐−–—―]{3,}$'), re.compile('^/$'), re.compile('^！\\s*[^！]+\\.mp3\\s*！$'), re.compile('^【ボイス欠落】$'), re.compile('^その次のシーン'), re.compile('^↓'), re.compile('^いったんブラックアウト$'), re.compile('^■■■.*統合■■■$'), re.compile('^（.*）$'), re.compile('^(?:共通ＢＡＤＥＮＤ|主人公人形化ＥＮＤ|姫空木おばけＥＮＤ)$'))
MACRO = re.compile('\\$\\{([^}]+)\\}')

def sort_key(path):
    label = path.stem.split('_', 1)[1] if '_' in path.stem else path.stem
    return tuple((int(part) if part.isdigit() else part.lower() for part in re.split('(\\d+)', label)))

def parse_payload(line, path, line_number):
    match = COMMAND.match(line)
    if not match:
        raise ValueError(f'{path}:{line_number}: malformed command {line!r}')
    name, payload = match.groups()
    if payload is None:
        return (name, {})
    try:
        value = json.loads(payload)
    except json.JSONDecodeError as error:
        raise ValueError(f'{path}:{line_number}: invalid JSON command payload') from error
    if not isinstance(value, dict):
        raise ValueError(f'{path}:{line_number}: expected an object payload')
    return (name, value)

def parse_condition(line, path, line_number):
    try:
        return json.loads(line[line.index('{'):])
    except json.JSONDecodeError as error:
        raise ValueError(f'{path}:{line_number}: invalid condition JSON') from error

def heroine_condition(condition, heroine_name):
    queries = condition.get('query', [])
    if not queries or not all((query.get('name') == 'HeroineName' for query in queries)):
        return None
    values = []
    for query in queries:
        operator = query.get('exp', '==')
        expected = str(query.get('value', ''))
        if operator in ('==', '==='):
            values.append(heroine_name == expected)
        elif operator in ('!=', '!=='):
            values.append(heroine_name != expected)
        else:
            return None
    condition_type = condition.get('type', 'and').lower()
    if condition_type == 'and':
        return all(values)
    if condition_type == 'or':
        return any(values)
    return None

def unlock_condition(condition):
    queries = condition.get('query', [])
    if not queries:
        return None
    names = {query.get('name') for query in queries}
    if len(names) != 1:
        return None
    unlock_name = names.pop()
    if not unlock_name or not unlock_name.endswith('Unlock'):
        return None
    branch_values = []
    for unlocked in (False, True):
        results = []
        for query in queries:
            operator = query.get('exp', '==')
            expected = str(query.get('value', ''))
            actual = '1' if unlocked else '0'
            if operator in ('==', '==='):
                results.append(actual == expected)
            elif operator in ('!=', '!=='):
                results.append(actual != expected)
            else:
                return None
        condition_type = condition.get('type', 'and').lower()
        if condition_type == 'and':
            branch_values.append(all(results))
        elif condition_type == 'or':
            branch_values.append(any(results))
        else:
            return None
    return (unlock_name, tuple(branch_values))

def clean_visible_text(text, macros):
    variants = [text]
    for name, values in macros.items():
        token = '${' + name + '}'
        if token not in text:
            continue
        variants = [variant.replace(token, value) for variant in variants for value in values]
    unresolved = sorted({name for variant in variants for name in MACRO.findall(variant)})
    if unresolved:
        raise ValueError(f'unresolved visible macro(s): {unresolved!r}')
    return list(dict.fromkeys(variants))

def visible_standalone(text, source_note):
    return not source_note and text not in NON_VISIBLE_SOURCE_LINES and (not any((pattern.search(text) for pattern in NON_VISIBLE_STANDALONE_PATTERNS)))

def format_message(label, body, macros):
    labels = clean_visible_text(label, macros)
    bodies = clean_visible_text(body, macros)
    if not body:
        return []
    rows = []
    for resolved_label in labels:
        for resolved_body in bodies:
            if resolved_label and resolved_label != 'System Message':
                rows.append(f'{resolved_label}「{resolved_body}」')
            else:
                rows.append(resolved_body)
    return list(dict.fromkeys(rows))

def strip_c_comments(lines):
    in_comment = False
    for line in lines:
        output = []
        cursor = 0
        while cursor < len(line):
            if in_comment:
                end = line.find('*/', cursor)
                if end < 0:
                    cursor = len(line)
                else:
                    cursor = end + 2
                    in_comment = False
            else:
                start = line.find('/*', cursor)
                if start < 0:
                    output.append(line[cursor:])
                    cursor = len(line)
                else:
                    output.append(line[cursor:start])
                    end = line.find('*/', start + 2)
                    if end < 0:
                        in_comment = True
                        cursor = len(line)
                    else:
                        cursor = end + 2
        yield ''.join(output)

def macro_defaults(scripts_dir):
    defaults = {}
    for path in scripts_dir.glob('*.was'):
        label = path.stem.split('_', 1)[1] if '_' in path.stem else path.stem
        if label != 'NewGame':
            continue
        for line in strip_c_comments(path.read_text(encoding='utf-8').splitlines()):
            if line.startswith('//') or line.startswith(';') or (not line.startswith('@@params')):
                continue
            _, payload = parse_payload(line, path, 0)
            for name, value in payload.get('parameter', {}).items():
                if name.endswith('Name') and isinstance(value, str) and (not value.startswith(('=', '+', '-'))):
                    defaults[name] = value
    return defaults

def copy_macros(macros):
    return {name: tuple(values) for name, values in macros.items()}

def merge_macros(first, second):
    merged = {}
    for name in first.keys() | second.keys():
        merged[name] = tuple(dict.fromkeys(first.get(name, ()) + second.get(name, ())))
    return merged

def set_unlock_macros(macros, unlock_name, unlocked, reveals, defaults, overrides):
    updated = copy_macros(macros)
    name = unlock_name.removesuffix('Unlock') + 'Name'
    if name in updated and name not in overrides:
        values = reveals.get(name, ()) if unlocked else ()
        fallback = defaults.get(name)
        if values:
            updated[name] = tuple(values)
        elif fallback is not None:
            updated[name] = (fallback,)
    return updated

def discover_macro_reveals(paths):
    reveals = {}
    for path in paths:
        for line in strip_c_comments(path.read_text(encoding='utf-8').splitlines()):
            if line.startswith('//') or line.startswith(';') or (not line.startswith('@@params')):
                continue
            _, payload = parse_payload(line, path, 0)
            for name, value in payload.get('parameter', {}).items():
                if name.endswith('Name') and isinstance(value, str) and (not value.startswith(('=', '+', '-'))):
                    reveals.setdefault(name, [])
                    if value not in reveals[name]:
                        reveals[name].append(value)
    return reveals

def initialize_unlock_variants(path, macros, overrides, reveals, defaults):
    for line in strip_c_comments(path.read_text(encoding='utf-8').splitlines()):
        if not line.startswith('@@if'):
            continue
        condition = parse_condition(line, path, 0)
        unlock = unlock_condition(condition)
        if not unlock:
            continue
        unlock_name, _ = unlock
        name = unlock_name.removesuffix('Unlock') + 'Name'
        if name not in macros or name in overrides:
            continue
        values = []
        if name in defaults:
            values.append(defaults[name])
        values.extend(reveals.get(name, ()))
        if values:
            macros[name] = tuple(dict.fromkeys(values))

def merge_alternative_rows(first, second):
    first_counts = Counter(first)
    second_counts = Counter()
    merged = list(first)
    for row in second:
        second_counts[row] += 1
        if second_counts[row] > first_counts[row]:
            merged.append(row)
    return merged

def extract_script(path, heroine_name, macro_defaults, macro_overrides, macro_reveals):
    text = path.read_text(encoding='utf-8')
    lines = list(strip_c_comments(text.splitlines()))
    rows = []
    counts = Counter()
    condition_stack = []
    macros = {name: (value,) for name, value in macro_defaults.items()}
    macros.update({name: (value,) for name, value in macro_overrides.items()})
    macros['HeroineName'] = (heroine_name,)
    initialize_unlock_variants(path, macros, macro_overrides, macro_reveals, macro_defaults)
    visible_message = None
    body = []
    standalone = []
    in_source_note = False

    def active():
        return all((frame['branch'] is not False for frame in condition_stack))

    def flush_message():
        nonlocal visible_message, body
        payload = ''.join(body).strip()
        if visible_message is not None:
            if payload and active():
                message_rows = format_message(visible_message, payload, macros)
                rows.extend(message_rows)
                counts['messages'] += len(message_rows)
            visible_message = None
            body = []

    def flush_standalone():
        nonlocal standalone
        payload = ''.join(standalone).strip()
        if payload and active() and visible_standalone(payload, in_source_note):
            standalone_rows = clean_visible_text(payload, macros)
            rows.extend((row for row in standalone_rows if row))
            counts['standalone'] += sum((bool(row) for row in standalone_rows))
        standalone = []
    for index, original in enumerate(lines, 1):
        line = original.rstrip('\r')
        stripped = line.strip()
        if line.startswith('__'):
            flush_message()
            flush_standalone()
            in_source_note = False
            condition_stack.clear()
            continue
        if not stripped:
            if visible_message is None:
                flush_standalone()
            continue
        if line.startswith('//') or line.startswith('////') or line.startswith(';'):
            if line.startswith('//;※') and '選択肢' not in line:
                in_source_note = True
            continue
        if line.startswith('@@'):
            flush_message()
            flush_standalone()
            in_source_note = False
            if line.startswith('@@if'):
                condition = parse_condition(line, path, index)
                value = heroine_condition(condition, heroine_name)
                frame = {'value': value, 'branch': value, 'start': len(rows), 'first': None, 'before_macros': copy_macros(macros), 'first_macros': None, 'else_macros': copy_macros(macros), 'else_seen': False}
                if value is None:
                    unlock = unlock_condition(condition)
                    if unlock:
                        unlock_name, branch_values = unlock
                        frame['else_macros'] = set_unlock_macros(macros, unlock_name, branch_values[0], macro_reveals, macro_defaults, macro_overrides)
                        macros = set_unlock_macros(macros, unlock_name, branch_values[1], macro_reveals, macro_defaults, macro_overrides)
                condition_stack.append(frame)
                counts['if'] += 1
                continue
            if line == '@@else':
                if not condition_stack:
                    raise ValueError(f'{path}:{index}: unmatched else')
                frame = condition_stack[-1]
                frame['else_seen'] = True
                if frame['value'] is None:
                    frame['first'] = rows[frame['start']:]
                    del rows[frame['start']:]
                    frame['first_macros'] = copy_macros(macros)
                    macros = frame['else_macros']
                    frame['branch'] = None
                else:
                    frame['branch'] = not frame['value']
                    if frame['value']:
                        frame['first_macros'] = copy_macros(macros)
                    macros = frame['before_macros']
                counts['else'] += 1
                continue
            if line == '@@endif':
                if not condition_stack:
                    raise ValueError(f'{path}:{index}: unmatched endif')
                frame = condition_stack.pop()
                if frame['value'] is None:
                    first = frame['first']
                    if first is None:
                        first = rows[frame['start']:]
                        second = []
                    else:
                        second = rows[frame['start']:]
                    rows[frame['start']:] = merge_alternative_rows(first, second)
                    first_macros = frame['first_macros'] or copy_macros(macros)
                    other_macros = macros if frame['else_seen'] else frame['before_macros']
                    macros = merge_macros(first_macros, other_macros)
                elif frame['value']:
                    macros = frame['first_macros'] or macros
                counts['endif'] += 1
                continue
            name, payload = parse_payload(line, path, index)
            if name == 'params' and active():
                for macro_name, value in payload.get('parameter', {}).items():
                    if macro_name in macros and macro_name not in macro_overrides and isinstance(value, str) and (not value.startswith(('=', '+', '-'))):
                        macros[macro_name] = (value,)
                continue
            if name == 'message':
                visible_message = str(payload.get('label', ''))
                counts['source_messages'] += 1
            elif name == 'selectlabel':
                choices = clean_visible_text(str(payload.get('label', '')), macros)
                if active():
                    rows.extend((choice for choice in choices if choice))
                    counts['choices'] += sum((bool(choice) for choice in choices))
            continue
        if line.startswith('\t'):
            segment = line[1:]
            if segment.startswith(HANGING_INDENT):
                segment = segment[1:]
            if visible_message is not None:
                body.append(segment)
            elif segment.strip():
                standalone.append(segment)
            continue
        if visible_message is not None:
            flush_message()
        if line in NON_VISIBLE_SOURCE_LINES:
            counts['source_annotations'] += 1
            continue
        standalone.append(line)
    flush_message()
    flush_standalone()
    if condition_stack:
        raise ValueError(f'{path}: unclosed condition block ({len(condition_stack)})')
    return (rows, counts)

def main():
    parser = argparse.ArgumentParser(description='Extract visible WAS text from a HanaAwase package.dat script dump.')
    parser.add_argument('--scripts', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--name', required=True, help='resolved value of the HeroineName slot')
    parser.add_argument('--macro', action='append', default=[], metavar='NAME=VALUE', help='override another visible text macro; repeat for multiple macros')
    parser.add_argument('--include-prefix', action='append', help='script label prefix to include; repeat to select multiple families')
    args = parser.parse_args()
    prefixes = tuple(args.include_prefix) if args.include_prefix else DEFAULT_SCRIPT_PREFIXES
    macro_overrides = {}
    for item in args.macro:
        if '=' not in item or not item.split('=', 1)[0]:
            parser.error(f'invalid --macro value {item!r}; expected NAME=VALUE')
        name, value = item.split('=', 1)
        macro_overrides[name] = value
    paths = []
    excluded = Counter()
    for path in args.scripts.glob('*.was'):
        label = path.stem.split('_', 1)[1] if '_' in path.stem else path.stem
        if label.startswith(prefixes):
            paths.append(path)
        elif label.startswith(('sample', 'Tutorial', 'NewGame', 'day_', 'initialize', 'MMM_', 'Ranking', 'MME_')):
            excluded['system/demo/control'] += 1
        else:
            excluded['other'] += 1
    all_rows = []
    totals = Counter()
    source_lines = 0
    defaults = macro_defaults(args.scripts)
    reveals = discover_macro_reveals(paths)
    for path in sorted(paths, key=sort_key):
        rows, counts = extract_script(path, args.name, defaults, macro_overrides, reveals)
        all_rows.extend(rows)
        totals.update(counts)
        source_lines += len(path.read_text(encoding='utf-8').splitlines())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(all_rows) + '\n')
    digest = hashlib.sha256(args.out.read_bytes()).hexdigest()
    print('scripts', len(paths), 'rows', len(all_rows), 'messages', totals['messages'], 'choices', totals['choices'])
    print('source_messages', totals['source_messages'], 'if/else/endif', totals['if'], totals['else'], totals['endif'])
    print('standalone', totals['standalone'], 'excluded', dict(excluded), 'source_lines', source_lines)
    print('bytes', args.out.stat().st_size, 'sha256', digest)
if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        raise SystemExit(1)
