# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

class ParseError(Exception):
    pass

class ScriptReader:

    def __init__(self, path, data, moji, emit=False):
        self.path = path
        self.data = data
        self.moji = moji
        self.pos = 8
        self.emit = emit
        self.events = []
        self.ops = Counter()
        self.command_log = []
        self.current_args = []
        self.commands = 0
        self.speaker = ''

    def require(self, size):
        if size < 0 or self.pos + size > len(self.data):
            raise ParseError(f'{self.path.name}@0x{self.pos:X}: need {size} bytes, file ends at 0x{len(self.data):X}')

    def u8(self):
        self.require(1)
        value = self.data[self.pos]
        self.pos += 1
        self.current_args.append(('b', value))
        return value

    def short(self):
        self.require(2)
        value = int.from_bytes(self.data[self.pos:self.pos + 2], 'little', signed=True)
        self.pos += 2
        self.current_args.append(('h', value))
        return value

    def int32(self):
        self.require(4)
        value = int.from_bytes(self.data[self.pos:self.pos + 4], 'little', signed=True)
        self.pos += 4
        self.current_args.append(('i', value))
        return value

    def string(self):
        size = self.u8()
        self.require(size)
        raw = self.data[self.pos:self.pos + size]
        self.pos += size
        value = self.decode(raw)
        self.current_args.append(('s', value))
        return value

    def decode(self, raw):
        output = []
        index = 0
        while index < len(raw):
            value = raw[index]
            if value == 0:
                break
            if value >= 192:
                if index + 1 >= len(raw):
                    raise ParseError(f'{self.path.name}@0x{self.pos - len(raw) + index:X}: dangling lead byte 0x{value:02X}')
                char_index = (value << 8 | raw[index + 1]) - 49152
                if not 0 <= char_index < len(self.moji):
                    raise ParseError(f'{self.path.name}@0x{self.pos - len(raw) + index:X}: moji index 0x{char_index:X} out of range')
                output.append(self.moji[char_index])
                index += 2
            else:
                output.append(chr(value))
                index += 1
        return ''.join(output)

    def text(self, text, kind='text', source_pos=None):
        if text:
            self.events.append({'kind': kind, 'text': text, 'speaker': self.speaker if kind == 'text' else '', 'pos': self.pos if source_pos is None else source_pos, 'file': self.path.name})

    def choices(self, count):
        values = []
        for index in range(max(count, 4)):
            value = self.string()
            if index < count and value:
                values.append(value)
        return values

    def optional_set_payload(self, target, fields):
        if self.pos == target:
            return []
        if target < 0 or target > len(self.data):
            raise ParseError(f'{self.path.name}@0x{self.pos:X}: invalid optional target 0x{target:X}')
        values = []
        for kind in fields:
            if kind == 'b':
                values.append(self.u8())
            elif kind == 'h':
                values.append(self.short())
            elif kind == 'i':
                values.append(self.int32())
            elif kind == 's':
                values.append(self.string())
        return values

    def command(self):
        start = self.pos
        op = self.u8()
        if op == 255:
            return False
        self.current_args = []
        self.ops[op] += 1
        self.commands += 1
        if op in (1, 2):
            self.u8()
            self.short()
        elif op in (16, 17):
            self.text(self.string(), source_pos=start)
        elif op == 18:
            self.events.append({'kind': 'click', 'text': '', 'speaker': '', 'pos': start, 'file': self.path.name})
        elif op == 19:
            self.events.append({'kind': 'clear', 'text': '', 'speaker': '', 'pos': start, 'file': self.path.name})
        elif op in (20, 21):
            self.u8()
        elif op == 22:
            self.speaker = self.string()
        elif op == 23:
            self.string()
        elif op == 24:
            self.short()
        elif op == 32:
            self.short()
            self.u8()
        elif op == 33:
            self.u8()
        elif op == 34:
            self.short()
            self.u8()
            self.u8()
        elif op == 35:
            self.u8()
            self.u8()
        elif op == 36:
            self.u8()
            self.u8()
            self.u8()
        elif op == 37:
            pass
        elif op == 38:
            self.short()
            self.u8()
        elif op == 48:
            self.u8()
            self.u8()
        elif op == 49 or op == 51:
            pass
        elif op == 50:
            self.u8()
            self.u8()
        elif op == 64 or op == 65 or op == 66:
            self.int32()
        elif op in (67, 69, 70):
            pass
        elif op == 68:
            wait_time = self.u8()
            wait_type = self.u8()
            self.events.append({'kind': 'wait', 'text': '', 'speaker': '', 'pos': start, 'file': self.path.name, 'wait_time': wait_time, 'wait_type': wait_type})
            if wait_type == 3 or (wait_time == 0 and wait_type == 0):
                self.events.append({'kind': 'click', 'text': '', 'speaker': '', 'pos': start, 'file': self.path.name})
        elif op == 80:
            self.u8()
            self.u8()
        elif op == 81:
            for _ in range(5):
                self.u8()
        elif op == 82:
            self.u8()
            self.u8()
        elif op == 83:
            self.u8()
            self.u8()
            self.string()
        elif op == 84 or op == 96:
            pass
        elif op == 85:
            event_type = self.u8()
            if event_type == 0:
                self.u8()
            elif event_type == 1:
                self.u8()
                for _ in range(4):
                    self.int32()
            elif event_type == 2:
                self.u8()
                self.u8()
        elif op == 97:
            self.string()
        elif op in (98, 99):
            self.short()
        elif op == 109:
            self.short()
            self.short()
            self.u8()
            self.u8()
            count = self.u8()
            for value in self.choices(count):
                self.text(value, kind='choice', source_pos=start)
        elif op == 110:
            target = self.int32()
            payload = self.optional_set_payload(target, ['i', 'h', 'h', 'h', 'h', 's'])
            if payload:
                self.text(payload[-1], kind='choice', source_pos=start)
        elif op == 111:
            pass
        elif op in (112, 115):
            count = self.u8()
            self.choices(count)
        elif op in (113, 116):
            target = self.int32()
            self.optional_set_payload(target, ['i', 'b', 's'])
        elif op in (114, 117, 120, 123, 126):
            pass
        elif op == 118:
            self.u8()
            self.string()
        elif op == 119:
            target = self.int32()
            self.optional_set_payload(target, ['i', 'b', 'b', 's'])
        elif op == 121:
            pass
        elif op == 122:
            target = self.int32()
            payload = self.optional_set_payload(target, ['i', 'h', 'h', 'b', 'b', 'b', 'b'])
            if payload:
                count = payload[-1]
                for value in self.choices(count):
                    self.text(value, kind='choice', source_pos=start)
        elif op == 124:
            kind = self.u8()
            nest = self.u8()
            count = self.u8()
            values = self.choices(count)
            for value in values:
                self.text(value, kind='choice', source_pos=start)
        elif op == 125:
            target = self.int32()
            payload = self.optional_set_payload(target, ['i', 'b', 'b', 's'])
            if payload:
                self.text(payload[-1], kind='choice', source_pos=start)
        elif 128 <= op <= 148:
            widths = {128: 'i', 129: 'h', 130: 'h', 131: 'i', 132: 'b'}
            kind = widths.get(op)
            if kind == 'i':
                self.int32()
            elif kind == 'h':
                self.short()
            elif kind == 'b':
                self.u8()
        elif 160 <= op <= 179:
            pass
        elif op == 192:
            self.u8()
        elif op == 193:
            self.u8()
        elif op == 194:
            count = self.u8() % 10
            for _ in range(count or 4):
                self.u8()
            for _ in range(4):
                self.short()
        elif op == 195:
            for _ in range(4):
                self.short()
        elif op in (196, 197, 200, 201, 202, 203, 206):
            self.u8()
        elif op == 198:
            self.int32()
        elif op == 199:
            sub = self.u8()
            if sub == 0:
                self.u8()
                for _ in range(3):
                    self.short()
            elif sub in (1, 2):
                self.u8()
        elif op == 204:
            self.u8()
            self.u8()
        elif op == 205:
            if self.u8() == 0:
                self.u8()
                self.u8()
        elif op == 207:
            self.short()
        elif op == 208:
            for _ in range(4):
                self.short()
        elif op == 209:
            for _ in range(6):
                self.short()
        elif op == 210:
            self.u8()
            self.short()
            self.short()
        elif op == 211:
            self.u8()
        elif op == 212:
            self.u8()
            self.u8()
        else:
            raise ParseError(f'{self.path.name}@0x{start:X}: unknown opcode 0x{op:02X}')
        return True

    def parse(self):
        if len(self.data) < 8:
            raise ParseError(f'{self.path.name}: too short for script header')
        save_tag_count = int.from_bytes(self.data[0:4], 'little')
        declared = int.from_bytes(self.data[4:8], 'little')
        if not 8 <= declared <= len(self.data):
            raise ParseError(f'{self.path.name}: invalid absolute script end 0x{declared:X}')
        if len(self.data) - declared != save_tag_count * 5:
            raise ParseError(f'{self.path.name}: save-tag trailer has {len(self.data) - declared} bytes, expected {save_tag_count * 5}')
        limit = declared
        terminated = False
        while self.pos < limit:
            start = self.pos
            opcode = self.data[start]
            if not self.command():
                terminated = True
                break
            self.command_log.append((start, opcode, self.pos, tuple(self.current_args)))
        if not terminated:
            raise ParseError(f'{self.path.name}: missing 0xFF end marker before 0x{limit:X}')
        if self.pos != limit:
            raise ParseError(f'{self.path.name}: cursor 0x{self.pos:X} differs from script end 0x{limit:X}')
        return {'path': self.path, 'events': self.events, 'ops': self.ops, 'command_log': self.command_log, 'commands': self.commands, 'body_end': limit, 'file_size': len(self.data), 'save_tags': save_tag_count}

def clean_text(value):
    value = value.replace('\t', ' ')
    value = re.sub('%C[0-9]', '', value)
    return value

def render_result(result):
    instructions = result['command_log']
    targets = set()
    conditional_opcodes = {64, 110, 113, 116, 119, 122, 125}
    transfer_opcodes = {64, 65, 66, 67, 110, 113, 116, 119, 122, 125}
    instruction_positions = {instruction[0] for instruction in instructions}
    for _, opcode, _, args in instructions:
        if opcode in conditional_opcodes | {65, 66} and args and (args[0][0] == 'i'):
            target = args[0][1]
            if target not in instruction_positions and target not in {result['body_end'] - 1, result['body_end']}:
                raise ParseError(f"{result['path'].name}: branch target 0x{target:X} is not a command boundary")
            if target in instruction_positions:
                targets.add(target)
    events_by_pos = {}
    for event in result['events']:
        events_by_pos.setdefault(event['pos'], []).append(event)
    output = []
    pending = []
    order = 0

    def flush_text():
        nonlocal pending, order
        if not any((clean_text(event['text']).strip() for event in pending)):
            pending = []
            return
        groups = []
        for event in pending:
            text = clean_text(event['text'])
            speaker = event['speaker']
            if groups and groups[-1][0] == speaker:
                groups[-1][1] += text
            else:
                groups.append([speaker, text])
        for speaker, text in groups:
            if text.strip():
                rendered = f'{speaker}{text}' if speaker and (not text.startswith(speaker)) else text
                output.append((pending[0]['pos'], order, rendered))
                order += 1
        pending = []
    for start, opcode, _, _ in instructions:
        if start in targets or opcode in transfer_opcodes:
            flush_text()
        for event in events_by_pos.get(start, []):
            if event['kind'] == 'text':
                pending.append(event)
            elif event['kind'] == 'choice':
                flush_text()
                text = clean_text(event['text'])
                if text.strip():
                    output.append((start, order, text))
                    order += 1
            elif event['kind'] in ('click', 'clear'):
                flush_text()
            elif event['kind'] == 'wait':
                wait_time = event.get('wait_time', 0)
                wait_type = event.get('wait_type', 0)
                if wait_type == 3 or (wait_time == 0 and wait_type == 0):
                    flush_text()
    flush_text()
    output.sort(key=lambda row: (row[0], row[1]))
    return ([row[2] for row in output], targets)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('game_root', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--probe', action='store_true')
    parser.add_argument('--macros', action='store_true')
    args = parser.parse_args()
    root = args.game_root
    streaming = root / 'BossGirl_Data' / 'StreamingAssets' / 'Adv' / 'Bin'
    moji = (streaming / 'moji.tbl').read_bytes().decode('utf-16le')
    actual_scripts = sorted(streaming.glob('*.bin'))
    expected_names = {f'{chapter:02d}-{day:02d}.bin' for chapter in range(1, 6) for day in range(1, 8)}
    actual_names = {path.name for path in actual_scripts}
    if actual_names != expected_names:
        raise ParseError(f'script set mismatch: missing={sorted(expected_names - actual_names)}, extra={sorted(actual_names - expected_names)}')
    all_events = []
    total_ops = Counter()
    results = []
    for path in actual_scripts:
        reader = ScriptReader(path, path.read_bytes(), moji)
        result = reader.parse()
        results.append(result)
        all_events.extend(result['events'])
        total_ops.update(result['ops'])
    if args.probe:
        print('scripts', len(results), 'commands', sum((item['commands'] for item in results)))
        print('opcodes', ' '.join((f'{op:02X}:{count}' for op, count in sorted(total_ops.items()))))
        for item in results:
            print(f"{item['path'].name}: commands={item['commands']} body_end=0x{item['body_end']:X} file_size={item['file_size']} events={len(item['events'])}")
            for event in item['events'][:12]:
                print(' ', event['kind'], event['speaker'], repr(event['text']))
    if args.macros:
        patterns = Counter()
        for event in all_events:
            for match in re.finditer('%[A-Za-z][0-9]*|\\\\\\\\.', event['text']):
                patterns[match.group(0)] += 1
        print('macro patterns', patterns.most_common())
        for item in results:
            for event in item['events']:
                if re.search('%|\\\\\\\\', event['text']):
                    print(item['path'].name, event['kind'], event['speaker'], repr(event['text']))
    if not args.probe and (not args.macros):
        lines = []
        branch_targets = 0
        for result in results:
            script_lines, script_targets = render_result(result)
            lines.extend(script_lines)
            branch_targets += len(script_targets)
        out = Path(args.output) if args.output else Path.cwd() / '提取结果' / '[PC-JP]少女首領の推理領域 -黄金島の密約-.txt'
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open('w', encoding='utf-8-sig', newline='\n') as handle:
            handle.write('\n'.join(lines))
        event_counts = Counter((event['kind'] for result in results for event in result['events']))
        print(out, 'rows', len(lines), 'scripts', len(results), 'commands', sum((item['commands'] for item in results)), 'text_records', event_counts['text'], 'choices', event_counts['choice'], 'pf_boundaries', event_counts['click'], 'branch_targets', branch_targets)
if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        raise
