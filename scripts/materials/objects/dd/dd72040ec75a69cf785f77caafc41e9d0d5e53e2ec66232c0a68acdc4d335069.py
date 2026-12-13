from __future__ import annotations
import _ptp_source_config_1756fec972 as _ptp_config
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
WORK = Path(__file__).resolve().parent
STREAM = WORK / 'update/Data/StreamingAssets'
SCRIPT_DIR = STREAM / 'Script'
SETTING = STREAM / 'Setting'
OUT_TEXT_DIR = Path(_ptp_config.value('input_3f536d7391'))
OUT_REPORT_DIR = Path(_ptp_config.value('input_a945ba343e'))
GAME_STEM = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
READING_PLAYER_NAME = 'サラ'
OUT_TEXT = OUT_TEXT_DIR / f'{GAME_STEM}.txt'
OUT_MAP = OUT_REPORT_DIR / f'{GAME_STEM}_来源映射.json'
OUT_LAYOUT = OUT_REPORT_DIR / f'{GAME_STEM}_页映射.json'
OUT_REPORT = OUT_REPORT_DIR / f'{GAME_STEM}_提取报告_20261210.md'
SCRIPT_CALL = re.compile('^\\s*(SET_TALK|SET_NOVEL)\\s*\\(')
REWORD_CALL = re.compile('^\\s*@REWORD(?:_DISP|_NOVEL)?\\s*\\(')
CHOICE_CALL = re.compile('^\\s*CHOICE_JUMP\\s*\\(')
RUBY = re.compile('#([^#]*?)#\\[[^\\]]*\\]')
DICT_MARK = re.compile('\\$([^$]*)\\$')
RECOVERED_TALK = {('EV406-003', 894): {'text': '「マインスターさん……」', 'asset': 'scenario_talk_data_assets_all_7eb73348761fca7a6925c5a271dbcf16.bundle', 'asset_path': 'Assets/App/AddressableAsset/ScenarioTalkData/EV406-003.asset', 'record_index': 158, 'record_line_number': 467}}

def split_args(source: str) -> list[str]:
    """Split one DSL invocation's argument body without interpreting escapes."""
    args: list[str] = []
    start = 0
    quoted = False
    escaped = False
    for i, ch in enumerate(source):
        if quoted:
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch == ',':
            args.append(source[start:i].strip())
            start = i + 1
    args.append(source[start:].strip())
    return args

def invocation(line: str, pattern: re.Pattern[str]) -> tuple[str, list[str]] | None:
    match = pattern.match(line)
    if not match:
        return None
    start = match.end()
    quoted = False
    escaped = False
    depth = 1
    end = None
    for i in range(start, len(line)):
        ch = line[i]
        if quoted:
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch == '(':
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0:
                end = i
                break
    if end is None:
        return None
    return (match.group(1) if match.lastindex else match.group(0).strip(), split_args(line[start:end]))

def unquote(raw: str) -> str:
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        return raw[1:-1]
    return raw

def reading_text(raw: str) -> str:
    text = unquote(raw)
    text = re.sub('\\\\\u3000?', '', text)
    text = RUBY.sub('\\1', text)
    text = DICT_MARK.sub('\\1', text)
    text = text.replace('&', READING_PLAYER_NAME)
    return text

def speech_view(text: str) -> str:
    """Ensure a named dialogue reading row is enclosed in Japanese quotes."""
    has_open = text.startswith('「')
    has_close = text.endswith('」')
    if has_open and has_close:
        return text
    if has_open:
        return text + '」'
    if has_close:
        return '「' + text
    return f'「{text}」'

def display_speaker(speaker: str) -> str:
    """Expand the confirmed player-name macro in a derived speaker label."""
    return speaker.replace('&', READING_PLAYER_NAME)

def content_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def strip_comments(lines: list[str]) -> list[str]:
    """Remove DSL comments while preserving physical line numbers."""
    result: list[str] = []
    in_block = False
    for line in lines:
        out: list[str] = []
        i = 0
        quoted = False
        escaped = False
        while i < len(line):
            if in_block:
                if line.startswith('*/', i):
                    in_block = False
                    i += 2
                else:
                    i += 1
                continue
            ch = line[i]
            if quoted:
                out.append(ch)
                if escaped:
                    escaped = False
                elif ch == '\\':
                    escaped = True
                elif ch == '"':
                    quoted = False
                i += 1
                continue
            if ch == '"':
                quoted = True
                out.append(ch)
                i += 1
            elif line.startswith('//', i):
                break
            elif line.startswith('/*', i):
                in_block = True
                i += 2
            else:
                out.append(ch)
                i += 1
        result.append(''.join(out))
    return result

def rows_from_csv(path: Path) -> list[list[str]]:
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))

def main() -> None:
    OUT_TEXT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_REPORT_DIR.mkdir(parents=True, exist_ok=True)
    story_rows = rows_from_csv(SETTING / 'STORYFLOW.csv')
    script_order: list[str] = []
    flow_rows: list[dict[str, str]] = []
    for row_num, row in enumerate(story_rows, 1):
        if len(row) < 3:
            continue
        name = row[2].strip()
        if not name:
            continue
        flow_rows.append({'row': row_num, 'name': name, 'enabled': row[1] if len(row) > 1 else ''})
        if name.endswith('.h'):
            name = name[:-2]
        if (SCRIPT_DIR / f'{name}.h').is_file() and name not in script_order:
            script_order.append(name)
    source_lines: dict[str, list[str]] = {}
    raw_source_lines: dict[str, list[str]] = {}
    script_hashes: dict[str, str] = {}
    for name in script_order:
        p = SCRIPT_DIR / f'{name}.h'
        raw_source_lines[name] = p.read_text(encoding='utf-8-sig').splitlines()
        source_lines[name] = strip_comments(raw_source_lines[name])
        script_hashes[name] = content_hash(p)
    choices_raw = rows_from_csv(SETTING / 'CHOICE.csv')
    choice_groups: dict[str, dict] = {}
    group_order: list[str] = []
    current: str | None = None
    for physical_row, row in enumerate(choices_raw, 1):
        if not row:
            continue
        if row[0].strip():
            current = row[0].strip()
            if current in ('番号', '選択肢'):
                current = None
                continue
            if current not in choice_groups:
                group_order.append(current)
                choice_groups[current] = {'question': row[2] if len(row) > 2 else '', 'speaker': row[1] if len(row) > 1 else '', 'options': [], 'rows': []}
        if current is None:
            continue
        if len(row) > 3 and row[3].strip():
            choice_groups[current]['options'].append({'text': row[3], 'csv_row': physical_row})
            choice_groups[current]['rows'].append(physical_row)
    choice_calls: dict[str, dict] = {}
    source_choice_hits: dict[str, list[tuple[str, int]]] = defaultdict(list)
    source_counter: Counter[str] = Counter()
    reword_counter: Counter[str] = Counter()
    reword_rows = []
    for name in script_order:
        lines = source_lines[name]
        for line_no, line in enumerate(lines, 1):
            m = SCRIPT_CALL.match(line)
            if m:
                source_counter[m.group(1)] += 1
                continue
            if REWORD_CALL.match(line):
                reword_counter[line.lstrip().split('(', 1)[0]] += 1
                reword_rows.append({'script': name, 'line': line_no, 'source': line.strip()})
                continue
            parsed = invocation(line, CHOICE_CALL)
            if parsed:
                _, args = parsed
                if len(args) >= 2:
                    choice_id = unquote(args[0])
                    targets = [unquote(x) for x in args[1:] if unquote(x) and unquote(x) != 'NULL']
                    choice_calls[choice_id] = {'script': name, 'line': line_no, 'targets': targets, 'raw_args': [unquote(x) for x in args[1:]]}
                    source_choice_hits[choice_id].append((name, line_no))
    output_lines: list[str] = []
    records: list[dict] = []
    pages: list[dict] = []
    kind_counts: Counter[str] = Counter()
    seen_question_count = 0
    emitted_choice_groups: set[str] = set()
    previous_reading = ''
    current_novel_page: list[int] = []
    novel_mode = False
    novel_pages_count = 0
    novel_merged_count = 0
    novel_segment_count = 0
    output_index_by_source: dict[tuple[str, int], list[int]] = defaultdict(list)

    def add_line(text: str, rec: dict, kind: str) -> int:
        nonlocal previous_reading
        output_lines.append(text)
        rec = dict(rec)
        rec['output_line'] = len(output_lines)
        rec['kind'] = kind
        records.append(rec)
        kind_counts[kind] += 1
        if rec.get('script') and rec.get('source_line'):
            output_index_by_source[rec['script'], rec['source_line']].append(len(output_lines))
        previous_reading = text
        return len(output_lines)

    def flush_novel(source: dict, terminator: str) -> None:
        nonlocal current_novel_page, novel_pages_count, novel_merged_count, novel_segment_count, previous_reading
        if not current_novel_page:
            return
        novel_pages_count += 1
        novel_segment_count += len(current_novel_page)
        if len(current_novel_page) > 1:
            merged = ''.join((output_lines[i - 1] for i in current_novel_page))
            merged_line = add_line(merged, {**source, 'source_segments': list(current_novel_page), 'terminator': terminator}, 'novel_page_merged')
            pages.append({'segments': list(current_novel_page), 'merged': merged_line, 'merged_text': merged, 'source': {'script': source.get('script'), 'terminator': terminator}})
            novel_merged_count += 1
        current_novel_page = []

    def emit_choice_group(choice_id: str, script: str, line_no: int) -> None:
        nonlocal seen_question_count
        if choice_id in emitted_choice_groups:
            return
        emitted_choice_groups.add(choice_id)
        group = choice_groups.get(choice_id)
        call = choice_calls.get(choice_id)
        if not group or not call:
            return
        valid_count = len(call['targets'])
        options = group['options'][:valid_count]
        question = reading_text('"' + group['question'] + '"') if group['question'] else ''
        prev = reading_text('"' + previous_reading + '"') if previous_reading else ''
        if question and question != prev:
            source_q_speaker = group['speaker'].strip()
            q_speaker = display_speaker(source_q_speaker)
            q_text = f'{q_speaker}{question}' if q_speaker else question
            add_line(q_text, {'script': script, 'source_line': line_no, 'choice_id': choice_id, 'csv_row': None, 'field': '問', 'source_text': group['question'], 'speaker': source_q_speaker, 'display_speaker': q_speaker, 'note': 'CHOICE.csv prompt'}, 'choice_prompt')
            seen_question_count += 1
        for idx, option in enumerate(options, 1):
            raw = option['text']
            text = reading_text('"' + raw + '"')
            add_line(text, {'script': script, 'source_line': line_no, 'choice_id': choice_id, 'choice_index': idx, 'target': call['targets'][idx - 1], 'csv_row': option['csv_row'], 'field': '選択肢', 'source_text': raw}, 'choice')
    novel_state_by_script: dict[str, dict] = {}
    for name in script_order:
        lines = source_lines[name]
        novel_mode = False
        current_novel_page = []
        for line_no, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith('NOVEL_START'):
                novel_mode = True
                continue
            if stripped.startswith('NOVEL_END'):
                flush_novel({'script': name, 'source_line': line_no}, 'NOVEL_END')
                novel_mode = False
                continue
            m = SCRIPT_CALL.match(line)
            if m:
                parsed = invocation(line, SCRIPT_CALL)
                recovered = None
                if not parsed:
                    recovered = RECOVERED_TALK.get((name, line_no))
                    if recovered:
                        parsed = ('SET_TALK', ['CHR_P', 'WIN', '"&"', '-1', '"' + recovered['text'] + '"'])
                if not parsed:
                    continue
                cmd, args = parsed
                if cmd == 'SET_NOVEL':
                    if len(args) != 4:
                        raise ValueError(f'unexpected SET_NOVEL arity at {name}:{line_no}: {len(args)}')
                    speaker_id, speaker, voice, raw_text = (unquote(x) for x in args)
                    text = reading_text(raw_text)
                    if not text:
                        continue
                    if speaker:
                        text = speech_view(text)
                    shown_speaker = display_speaker(speaker)
                    display = f'{shown_speaker}{text}' if shown_speaker else text
                    idx = add_line(display, {'script': name, 'source_line': line_no, 'command': cmd, 'speaker_id': speaker_id, 'speaker': speaker, 'display_speaker': shown_speaker, 'voice': voice, 'source_text': unquote(raw_text), 'source_literal': raw_text}, 'novel_segment')
                    current_novel_page.append(idx)
                    continue
                if len(args) != 5:
                    raise ValueError(f'unexpected SET_TALK arity at {name}:{line_no}: {len(args)}')
                speaker_id, mode, speaker, voice, raw_text = (unquote(x) for x in args)
                text = reading_text(raw_text)
                if not text:
                    continue
                if speaker:
                    text = speech_view(text)
                shown_speaker = display_speaker(speaker)
                display = f'{shown_speaker}{text}' if shown_speaker else text
                add_line(display, {'script': name, 'source_line': line_no, 'command': cmd, 'mode': mode, 'speaker_id': speaker_id, 'speaker': speaker, 'display_speaker': shown_speaker, 'voice': voice, 'source_text': unquote(raw_text), 'source_literal': raw_text, **({'source_excerpt': raw_source_lines[name][line_no - 1], 'recovery': {'basis': 'matching native Addressables SetTalkLineData record', **recovered}} if recovered else {})}, 'dialogue')
                continue
            if stripped.startswith('NEXT_PAGE') and novel_mode:
                flush_novel({'script': name, 'source_line': line_no}, 'NEXT_PAGE')
                continue
            parsed = invocation(line, CHOICE_CALL)
            if parsed:
                _, args = parsed
                if args:
                    emit_choice_group(unquote(args[0]), name, line_no)
        if current_novel_page:
            flush_novel({'script': name, 'source_line': len(lines)}, 'script_end')
    dictionary_rows = rows_from_csv(SETTING / 'DICT.csv')
    dictionary_count = 0
    for row_num, row in enumerate(dictionary_rows, 1):
        if len(row) < 3 or not row[0].strip() or row[0].strip().startswith('//'):
            continue
        word, body = (row[1], row[2])
        if not word or not body:
            continue
        body = body.replace('\r', '').replace('\n', '')
        display_word = reading_text('"' + word + '"')
        display_body = reading_text('"' + body + '"')
        add_line(f'【{display_word}】{display_body}', {'setting': 'DICT.csv', 'csv_row': row_num, 'id': row[0], 'field': '見出し語/解説', 'source_word': word, 'source_text': row[2], 'reading': row[3] if len(row) > 3 else '', 'ruby_word': row[4] if len(row) > 4 else ''}, 'dictionary')
        dictionary_count += 1
    raw_bytes = ('\ufeff' + '\n'.join(output_lines) + '\n').encode('utf-8')
    OUT_TEXT.write_bytes(raw_bytes)
    layout_doc = {'pages': pages, 'schema': 'pretrans-extraction-layout-v1', 'source': 'Unity IL2CPP v39 / SET_NOVEL buffers terminated by NEXT_PAGE or NOVEL_END'}
    OUT_LAYOUT.write_text(json.dumps(layout_doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    map_doc = {'project': '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女', 'mode': 'reading/pretranslation', 'platform': 'Nintendo Switch', 'source_version': {'base_title_id': '01007FF023A0E000', 'update_title_id': '01007FF023A0E800', 'update_version': 65536}, 'source_scripts': script_hashes, 'records': records, 'excluded_reword_records': reword_rows, 'storyflow_rows': flow_rows, 'choice_group_audit': {'csv_groups': len(choice_groups), 'script_calls': len(choice_calls), 'groups_without_script_call': [k for k in group_order if k not in choice_calls], 'calls_without_csv_group': [k for k in choice_calls if k not in choice_groups], 'choices_with_more_csv_rows_than_targets': [{'id': k, 'script': v['script'], 'line': v['line'], 'csv_options': len(choice_groups.get(k, {}).get('options', [])), 'targets': len(v['targets']), 'raw_targets': v['raw_args']} for k, v in choice_calls.items() if len(choice_groups.get(k, {}).get('options', [])) > len(v['targets'])], 'choice_call_targets': choice_calls}}
    OUT_MAP.write_text(json.dumps(map_doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    talk_count = source_counter['SET_TALK']
    novel_count = source_counter['SET_NOVEL']
    unused_groups = [k for k in group_order if k not in choice_calls]
    target_option_count = sum((len(x['targets']) for x in choice_calls.values()))
    cancelled_options = sum((max(0, len(choice_groups.get(k, {}).get('options', [])) - len(v['targets'])) for k, v in choice_calls.items()))
    novel_rows = [r for r in records if r.get('kind') == 'novel_segment']
    invalid_source_notes = [_ptp_config.value('text_data_817978598b'), _ptp_config.value('text_data_a20a9135c9')]
    chap_nodes = sum((1 for r in flow_rows if r['name'].startswith('CHAP')))
    interlude_nodes = sum((1 for r in flow_rows if r['name'].startswith('Interlude')))
    report = f"# 《薄桜鬼異聞 ベレジンスキーの魔女》原文提取报告\n\n- 版式：双版对照\n- 阅读文本：`{OUT_TEXT}`，{len(output_lines):,} 行，UTF-8 BOM、LF、无空行。\n- 页映射：`{OUT_LAYOUT}`；源字段和派生行映射：`{OUT_MAP}`。\n- 来源与版本：本体 Title ID `01007FF023A0E000`（v0）及更新 `01007FF023A0E800`（v65536）；剧情按 `STORYFLOW.csv` 首次出现顺序读取 {len(script_order)}{_ptp_config.value('text_data_d57b2988d3')}{talk_count:,} 条 `SET_TALK`；{novel_count:,} 条 `SET_NOVEL`；{novel_pages_count:,} 个小说页，其中 {novel_merged_count:,} 页有多段并附整页合并行；{len(choice_calls):,} 个实际选择点，{target_option_count:,} 条有效选项；{seen_question_count:,} 条未与紧邻对白重复的题面；{dictionary_count:,} 条辞典。另有 {cancelled_options:,} 条 CSV 选项明确超出有效分支数并取消，另有 {len(unused_groups)} 组 CSV 选项没有剧情调用。\n- 姓名与标记：消息框说话人字段按原生消息窗显示路径与背景框内控件布局同行关联；旁白空名不加前缀。按用户确认的默认名「{READING_PLAYER_NAME}{_ptp_config.value('text_data_d12eaabf11')}{len(script_order)} 个脚本；选择点、有效目标、CSV 选项、字典条目均以来源映射保留物理位置。\n- 字段异常与包内交叉校验：\n  - `{invalid_source_notes[0]}`\n  - `{invalid_source_notes[1]}`\n- 尚未收录：{chap_nodes} 个 CHAP 章卡入口及 {interlude_nodes}{_ptp_config.value('text_data_5604c83adc')}{chr(10).join(('- ' + x for x in ['１. オープニング', '２．いつもの一幕', '３．領主会議', '４．各自の想い']))}\n"
    OUT_REPORT.write_text(report, encoding='utf-8')
    print(json.dumps({'text': str(OUT_TEXT), 'bytes': len(raw_bytes), 'sha256': hashlib.sha256(raw_bytes).hexdigest(), 'report': str(OUT_REPORT), 'map': str(OUT_MAP), 'layout': str(OUT_LAYOUT), 'lines': len(output_lines), 'counts': dict(kind_counts), 'scripts': len(script_order), 'talk_commands': talk_count, 'novel_commands': novel_count, 'novel_pages': novel_pages_count, 'novel_merged_pages': novel_merged_count, 'choice_groups': len(choice_calls), 'choice_targets': target_option_count, 'cancelled_options': cancelled_options, 'choice_prompts': seen_question_count, 'dictionary': dictionary_count, 'unused_groups': unused_groups, 'unmapped_script_files': sorted((p.stem for p in SCRIPT_DIR.glob('*.h') if p.stem not in script_order)), 'source_commands': dict(source_counter), 'reword_commands': dict(reword_counter)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
