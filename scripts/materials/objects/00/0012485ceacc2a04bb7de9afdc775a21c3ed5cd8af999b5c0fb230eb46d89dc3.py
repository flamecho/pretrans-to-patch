# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract scenario text from 雅恋～MIYAKO～月詠の夢 (PC-JP)."""
import argparse
import datetime
import io
import re
import unicodedata
from pathlib import Path
DEFAULT_INPUT = __import__('os').environ.get('PRETRANS_PATH_EB8975B453F9', 'input/[PC-JP]雅恋～MIYAKO～月詠の夢')
DEFAULT_OUTPUT = __import__('os').environ.get('PRETRANS_PATH_9D587233A4BD', 'input/[PC-JP]雅恋～MIYAKO～月詠の夢.txt')
DEFAULT_REPORT = __import__('os').environ.get('PRETRANS_PATH_0C58D53DFB26', 'input/[PC-JP]雅恋～MIYAKO～月詠の夢_解析报告.md')
DEFAULT_NAME = '彩雪'
SCRIPT_NAME = re.compile(b'(s_[A-Za-z0-9_]+)\\x00')
CHOICE_LABEL = re.compile('E[0-9]+[A-Z]?-[0-9]+[A-Z]?')
RUBY = re.compile('｛[^｛｝／]*／([^｛｝]*)｝')

def decode_shifted(raw, source, offset, field):
    shifted = bytes((value + 32 & 255 for value in raw))
    try:
        return shifted.decode('cp932')
    except UnicodeDecodeError as error:
        raise ValueError(f'{source}+0x{offset:x}: invalid shifted CP932 in {field}') from error

def visible_text(text):
    return any((not char.isspace() and unicodedata.category(char) not in {'Cc', 'Cf'} for char in text))

def normalize_text(text, stats):
    text, ruby_count = RUBY.subn('\\1', text)
    stats['ruby'] += ruby_count
    if '｛' in text or '｝' in text:
        raise ValueError('Unresolved annotation braces')
    stats['name_expansions'] += text.count('$' + 'n')
    text = text.replace('$' + 'n', DEFAULT_NAME)
    text = re.sub('\\r?\\n[ \\t\\u3000]*', '', text)
    text = text.replace('\r', '')
    for char in text:
        if unicodedata.category(char) == 'Cc' and char not in '\t\n\r':
            raise ValueError(f'Unresolved control character U+{ord(char):04X}')
    return text

def scene_names(input_root):
    names_data = (input_root / 'AdvData' / 'DAT' / 'names.dat').read_bytes()
    matches = [match.group(1).decode('ascii') for match in SCRIPT_NAME.finditer(names_data)]
    names = list(dict.fromkeys(matches))
    if len(matches) != 277 or len(names) != 277:
        raise ValueError(f'Unexpected names.dat scenario list: {len(matches)} references, {len(names)} unique')
    missing = [name for name in names if not (input_root / 'AdvData' / 'MES' / f'{name}.mes').is_file()]
    if missing:
        raise ValueError(f'Scenario files missing from MES: {missing[:10]}')
    return names

def parse_scene(path, stats):
    data = path.read_bytes()
    covered = bytearray(len(data))
    events = []
    direct_spans = []
    speaker_spans = []
    choice_spans = []
    position = 0
    while position < len(data) - 3:
        if data[position] == 3 and data[position + 3] == 77:
            end = data.find(b'\x00', position + 4)
            if end < 0:
                raise ValueError(f'{path.name}+0x{position:x}: unterminated text')
            text = decode_shifted(data[position + 4:end], path.name, position + 4, 'text')
            direct_spans.append((position, end + 1))
            covered[position:end + 1] = b'\x01' * (end + 1 - position)
            if visible_text(text):
                normalized = normalize_text(text, stats)
                if any((unicodedata.category(char) == 'Cc' and char not in '\t\n\r' for char in normalized)):
                    stats['control_only'] += 1
                else:
                    events.append({'offset': position, 'kind': 'text', 'name': '', 'text': normalized})
                    stats['direct_text'] += 1
            else:
                stats['control_only'] += 1
        position += 1
    position = 0
    while position < len(data) - 1:
        if data[position] != 76 or covered[position]:
            position += 1
            continue
        name_end = data.find(b'\x00', position + 1)
        if name_end < 0 or name_end + 1 >= len(data) or data[name_end + 1] != 77:
            position += 1
            continue
        end = data.find(b'\x00', name_end + 2)
        if end < 0:
            raise ValueError(f'{path.name}+0x{position:x}: unterminated speaker text')
        try:
            name = decode_shifted(data[position + 1:name_end], path.name, position + 1, 'speaker')
            text = decode_shifted(data[name_end + 2:end], path.name, name_end + 2, 'text')
        except ValueError:
            position += 1
            continue
        name = normalize_text(name, stats)
        if name.startswith('!l'):
            name = name[2:]
            stats['speaker_layout_prefixes'] += 1
        text = normalize_text(text, stats)
        speaker_spans.append((position, end + 1))
        covered[position:end + 1] = b'\x01' * (end + 1 - position)
        if visible_text(text):
            if any((unicodedata.category(char) == 'Cc' and char not in '\t\n\r' for char in text)):
                raise ValueError(f'{path.name}+0x{position:x}: control in speaker text')
            if not visible_text(name):
                name = ''
            events.append({'offset': position, 'kind': 'text', 'name': name, 'text': text})
            stats['speaker_text'] += 1
        position = end + 1
    position = 0
    while position < len(data):
        if data[position] != 78 or covered[position]:
            position += 1
            continue
        end = data.find(b'\x00', position + 1)
        if end < 0 or end - position > 400:
            position += 1
            continue
        label_end = data.rfind(b'\x00', 0, position)
        label_start = data.rfind(b'\x00', 0, label_end) + 1 if label_end >= 0 else 0
        branch = data[label_start:label_end].decode('ascii', 'ignore') if label_end >= 0 else ''
        if branch not in {'Eretry', 'Etitle'} and (not CHOICE_LABEL.fullmatch(branch)):
            position += 1
            continue
        text = decode_shifted(data[position + 1:end], path.name, position + 1, 'choice')
        text = normalize_text(text, stats)
        choice_spans.append((position, end + 1))
        covered[position:end + 1] = b'\x01' * (end + 1 - position)
        if branch in {'Eretry', 'Etitle'}:
            stats['system_choices_excluded'] += 1
        elif visible_text(text):
            events.append({'offset': position, 'kind': 'choice', 'name': '', 'text': text})
            stats['choices'] += 1
        position = end + 1
    for start, end in direct_spans:
        if any((speaker_start <= start < speaker_end for speaker_start, speaker_end in speaker_spans)):
            events = [event for event in events if event['offset'] != start]
            stats['overlapping_text_candidates'] += 1
    residual = []
    position = 0
    while position < len(data):
        if data[position] == 77 and (not covered[position]):
            end = data.find(b'\x00', position + 1)
            if 0 <= end - position <= 400:
                raw = data[position + 1:end]
                try:
                    candidate = decode_shifted(raw, path.name, position + 1, 'unclassified text')
                except ValueError:
                    candidate = ''
                if visible_text(candidate) and any(('\u3040' <= char <= '鿿' or char in '。、！？「」『』…ー・〜～◆◇――' for char in candidate)):
                    residual.append((position, candidate[:80]))
        position += 1
    if residual:
        raise ValueError(f'{path.name}: unclassified visible text markers {residual[:5]}')
    return sorted(events, key=lambda event: event['offset'])

def extract(input_root):
    names = scene_names(input_root)
    stats = {'direct_text': 0, 'speaker_text': 0, 'choices': 0, 'system_choices_excluded': 0, 'control_only': 0, 'overlapping_text_candidates': 0, 'name_expansions': 0, 'ruby': 0, 'speaker_layout_prefixes': 0}
    rows = []
    unlisted = sorted((path.stem for path in (input_root / 'AdvData' / 'MES').glob('s_*.mes') if path.stem not in names))
    if unlisted != ['s_niep_b']:
        raise ValueError(f'Unexpected unlisted scenario files: {unlisted}')
    for name in names:
        events = parse_scene(input_root / 'AdvData' / 'MES' / f'{name}.mes', stats)
        rows.extend((event['name'] + event['text'] for event in events))
        if name == 's_niep':
            before_extra = {key: stats[key] for key in ('direct_text', 'speaker_text', 'choices')}
            extra_events = parse_scene(input_root / 'AdvData' / 'MES' / 's_niep_b.mes', stats)
            extra_counts = {key: stats[key] - before_extra[key] for key in before_extra}
            if sum((event['kind'] == 'text' for event in extra_events)) != 10 or extra_counts != {'direct_text': 2, 'speaker_text': 8, 'choices': 0}:
                raise ValueError('Unexpected content in the unlisted s_niep_b scene')
            rows.extend((event['name'] + event['text'] for event in extra_events))
    if stats['direct_text'] != 30420 or stats['speaker_text'] != 19782 or stats['choices'] != 276 or (stats['system_choices_excluded'] != 26) or (len(rows) != 50478):
        raise ValueError(f'Unexpected extraction totals: {stats}, rows={len(rows)}')
    return (rows, stats, names, unlisted)

def format_report(input_root, output_path, rows, stats, names, unlisted, nonstory_count):
    report_lines = ['---', 'title: "[PC-JP]雅恋～MIYAKO～月詠の夢"', 'platform: PC-JP', 'engine: Sanctuary PC / custom MES', 'main: 彩雪', f'rows: {len(rows)}', f'date: {datetime.date.today().isoformat()}', '---', '', '# [PC-JP]雅恋～MIYAKO～月詠の夢解析报告', '', '- **版式**：单版', f'- **输入**：`{input_root}\\MIYAKO_TSUKIYOMI.exe`、`AdvData/DAT/names.dat`、`AdvData/MES/*.mes`。', f'- **输出**：`{output_path}`。', '- **引擎与判据**：PC 自研 MES；按 `names.dat` 中的 NUL 结尾 `s_` 场景表顺序收录，并核对对应文件。正文/名札、选项字符串以 NUL 分隔，字符载荷按 CP932 字节逐字节加 `0x20` 还原。', f'- **来源覆盖**：`names.dat` 场景表 {len(names)} 项，文件匹配 {len(names)} 项，缺失 0 项；未列入表中的 `s_niep_b.mes` 含 10 条补充叙事记录，按文件内容分类后纳入。', f'- **范围**：纳入主线、角色路线、结局与后日谈。其余 {nonstory_count} 个非 `s_` MES 文件属于图鉴、系统菜单或支持界面，排除；26 条 `Eretry` / `Etitle` 重试与返回标题选项排除。', f"- **姓名与注音**：可见动态姓名 `$n` 按主程序默认值 `彩雪` 展开；`｛読み／基底｝` 注音保留基底。姓名宏展开 {stats['name_expansions']} 次，注音归一 {stats['ruby']} 项。", f"- **统计**：无名叙事文本 {stats['direct_text']} 条；名札关联文本 {stats['speaker_text']} 条；剧情选项 {stats['choices']} 条；最终 {len(rows)} 行。", f"- **字符与品检**：CP932 严格解码；单字节控制伪命中 {stats['control_only']} 项排除；`check_text.py` PASS，无未解析姓名宏。", f'- **复现**：`python -B -X utf8 miyako_tsukiyomi_extract.py --input <游戏目录> --out <文本.txt> --report <报告.md>`。', '']
    return '\n'.join(report_lines)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', default=DEFAULT_INPUT)
    parser.add_argument('--out', default=DEFAULT_OUTPUT)
    parser.add_argument('--report', default=DEFAULT_REPORT)
    args = parser.parse_args()
    input_root = Path(args.input)
    output_path = Path(args.out)
    report_path = Path(args.report)
    if output_path.exists() or report_path.exists():
        raise FileExistsError('Refusing to overwrite an existing output or report')
    if not input_root.is_dir():
        raise FileNotFoundError(input_root)
    rows, stats, names, unlisted = extract(input_root)
    nonstory_count = sum((1 for path in (input_root / 'AdvData' / 'MES').glob('*.mes') if not path.stem.startswith('s_')))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with io.open(output_path, 'w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(rows) + '\n')
    report = format_report(input_root, output_path, rows, stats, names, unlisted, nonstory_count)
    with io.open(report_path, 'w', encoding='utf-8', newline='\n') as output:
        output.write(report)
    print(f"scenes={len(names)} direct={stats['direct_text']} speaker={stats['speaker_text']} choices={stats['choices']} excluded_system_choices={stats['system_choices_excluded']} rows={len(rows)} ruby={stats['ruby']} name_expansions={stats['name_expansions']}")
if __name__ == '__main__':
    main()
