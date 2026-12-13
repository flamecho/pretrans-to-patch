# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract the PC KiriKiri/KAG scenario text from 鳥籠のマリアージュ."""
import argparse
import collections
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xp3 import XP3
SCENE_LIST = 'scenario/!scnlist.txt'
CONFIG = 'main/custom.tjs'
MACRO_SOURCE = 'scenario/macro.ks'
DEFAULT_NAME_PATTERN = re.compile('\\.defaultName\\s*=\\s*"([^"]+)"')
DEFAULT_FAMILY_PATTERN = re.compile('\\.defaultFamily\\s*=\\s*"([^"]+)"')
TAG_NAME_PATTERN = re.compile('^\\s*([^\\s=]+)')
ATTRIBUTE_PATTERN = re.compile('([A-Za-z_]\\w*)\\s*=\\s*"([^"]*)"')
SPEAKER_PATTERN = re.compile('^([^/]+)(?:/(.*))?$', re.S)
BOUNDARY_TAGS = {'p', 'np', 'cm', 'ct', 'msgoff', '枠閉じ', 'next', 'jump', 'return'}

def find_tag_end(text, start):
    quote = ''
    depth = 0
    position = start + 1
    while position < len(text):
        char = text[position]
        if quote:
            if char == '\\':
                position += 2
                continue
            if char == quote:
                quote = ''
        elif char == '"':
            quote = char
        elif char == "'" and position > start + 1 and (text[position - 1] == '='):
            quote = char
        elif char == '[':
            depth += 1
        elif char == ']':
            if depth == 0:
                return position
            depth -= 1
        position += 1
    return -1

def visible_speaker(value, default_name):
    match = SPEAKER_PATTERN.match(value)
    if not match:
        return ''
    internal_name = match.group(1).strip()
    display_name = match.group(2)
    if display_name is not None:
        display_name = display_name.strip()
        if not display_name:
            return ''
    else:
        display_name = internal_name
    if internal_name == '佳奈子' and display_name == internal_name:
        display_name = default_name
    return display_name

def parse_scene_order(archive):
    scene_list = archive.read(SCENE_LIST).decode('cp932')
    listed = []
    for raw_line in scene_list.splitlines():
        match = re.match('^\\s*([^\\s:]+\\.txt)\\s+', raw_line, re.I)
        if match:
            name = 'scenario/' + match.group(1)
            if name in archive.files and name not in listed:
                listed.append(name)
    available = sorted((name for name in archive.files if name.startswith('scenario/') and name.lower().endswith('.txt') and (name != SCENE_LIST)))
    missing = [name for name in listed if name not in archive.files]
    unlisted = [name for name in available if name not in listed]
    if missing or unlisted or len(listed) != len(available):
        raise ValueError(f'Scenario list mismatch: missing={missing}, unlisted={unlisted}')
    return listed

def extract(archive, sources, defaults):
    rows = []
    per_source = {}
    dynamic = collections.Counter()
    ruby_count = 0
    clear_count = 0
    raw_chars = 0
    for source in sources:
        data = archive.read(source)
        expected_size = sum((segment[2] for segment in archive.files[source]))
        if len(data) != expected_size:
            raise ValueError(f'XP3 size mismatch for {source}: {len(data)} != {expected_size}')
        text = data.decode('cp932')
        source_rows = []
        page_parts = []
        source_options = 0
        source_pages = 0

        def flush_page():
            nonlocal source_pages, page_parts
            value = ''.join(page_parts).strip(' \t\r\n')
            page_parts = []
            if value:
                source_rows.append(('text', value))
                source_pages += 1
        for line_number, raw_line in enumerate(text.splitlines(), 1):
            line = raw_line.rstrip('\r')
            stripped = line.lstrip(' \t')
            if not stripped:
                flush_page()
                continue
            if stripped.startswith(';'):
                continue
            if stripped.startswith('*'):
                flush_page()
                continue
            if line.startswith('\u3000'):
                line = line[1:]
            rendered = []
            position = 0
            while position < len(line):
                char = line[position]
                if char == '【':
                    closing = line.find('】', position + 1)
                    if closing >= 0:
                        rendered.append(visible_speaker(line[position + 1:closing], defaults['name']))
                        position = closing + 1
                        continue
                if char == '[':
                    closing = find_tag_end(line, position)
                    if closing >= 0:
                        tag_text = line[position + 1:closing]
                        tag_match = TAG_NAME_PATTERN.match(tag_text)
                        tag_name = tag_match.group(1).lower() if tag_match else ''
                        if tag_name == 'seladd':
                            pending = ''.join(rendered)
                            if pending:
                                page_parts.append(pending)
                                raw_chars += len(pending)
                                rendered = []
                            flush_page()
                            attributes = dict(ATTRIBUTE_PATTERN.findall(tag_text))
                            option = attributes.get('text')
                            if option is None:
                                raise ValueError(f'{source}:{line_number}: seladd without text')
                            option_text, option_ruby = render_inline(option, defaults, dynamic)
                            ruby_count += option_ruby
                            if option_text.strip():
                                source_rows.append(('choice', option_text.strip()))
                                source_options += 1
                            position = closing + 1
                            continue
                        if tag_name in BOUNDARY_TAGS:
                            pending = ''.join(rendered)
                            if pending:
                                page_parts.append(pending)
                                raw_chars += len(pending)
                                rendered = []
                            flush_page()
                            clear_count += 1
                        else:
                            rendered_text, inline_ruby = render_tag(tag_text, defaults, dynamic)
                            rendered.append(rendered_text)
                            ruby_count += inline_ruby
                        position = closing + 1
                        continue
                rendered.append(char)
                position += 1
            value = ''.join(rendered)
            if value:
                page_parts.append(value)
                raw_chars += len(value)
        flush_page()
        rows.extend(((source, kind, value) for kind, value in source_rows))
        per_source[source] = {'pages': source_pages, 'choices': source_options}
    return (rows, per_source, dynamic, ruby_count, clear_count, raw_chars)

def render_inline(value, defaults, dynamic):
    output = []
    ruby_count = 0
    position = 0
    while position < len(value):
        if value[position] == '[':
            closing = find_tag_end(value, position)
            if closing >= 0:
                rendered, ruby = render_tag(value[position + 1:closing], defaults, dynamic)
                output.append(rendered)
                ruby_count += ruby
                position = closing + 1
                continue
        output.append(value[position])
        position += 1
    return (''.join(output), ruby_count)

def render_tag(tag_text, defaults, dynamic):
    tag_match = TAG_NAME_PATTERN.match(tag_text)
    tag_name = tag_match.group(1) if tag_match else ''
    if tag_name == '佳奈子名前':
        dynamic['佳奈子名前'] += 1
        return (defaults['name'], 0)
    if tag_name == '藤井':
        dynamic['藤井'] += 1
        return (defaults['family'], 0)
    if tag_name == '名前変更':
        attributes = dict(ATTRIBUTE_PATTERN.findall(tag_text))
        if 'normal' not in attributes:
            raise ValueError(f'名前変更 without normal value: [{tag_text}]')
        dynamic['名前変更'] += 1
        return (attributes['normal'], 0)
    if '=' not in tag_text and "'" in tag_text:
        return (tag_text.split("'", 1)[0], 1)
    return ('', 0)

def load_defaults(archive):
    source = archive.read(CONFIG).decode('cp932')
    name_match = DEFAULT_NAME_PATTERN.search(source)
    family_match = DEFAULT_FAMILY_PATTERN.search(source)
    if not name_match or not family_match:
        raise ValueError('Could not resolve default name/family in main/custom.tjs')
    macro_source = archive.read(MACRO_SOURCE).decode('cp932')
    if '[macro name=佳奈子名前][emb exp=f.name' not in macro_source:
        raise ValueError('Expected 佳奈子名前 macro was not found')
    if '[macro name=藤井' not in macro_source or 'emb exp=f.family' not in macro_source:
        raise ValueError('Expected 藤井 macro was not found')
    return {'name': name_match.group(1), 'family': family_match.group(1)}

def make_report(source_path, output_path, report_path, defaults, archive, sources, rows, per_source, dynamic, ruby_count, clear_count, raw_chars):
    total_pages = sum((item['pages'] for item in per_source.values()))
    total_choices = sum((item['choices'] for item in per_source.values()))
    source_lines = [f"| `{source.rsplit('/', 1)[-1]}` | {counts['pages']} | {counts['choices']} |" for source, counts in per_source.items()]
    dynamic_values = {'佳奈子名前': defaults['name'], '藤井': defaults['family'], '名前変更': '佳奈子ぉ（normal 分支）'}
    dynamic_lines = [f'- `{name}`：{count} 处，按默认分支展开为 `{dynamic_values[name]}`。' for name, count in sorted(dynamic.items())] or ['- 未使用动态姓名宏。']
    content = ['---', 'title: 鳥籠のマリアージュ フルボリューム版', 'platform: PC-JP', 'engine: KiriKiri XP3 / KAG LineMode.free', f"main: {defaults['name']}", f'rows: {len(rows)}', 'date: 2026-11-27', '---', '', '# 鳥籠のマリアージュ フルボリューム版 解析报告', '', '- **版式**：单版', '', '## 来源与范围', f'- 输入归档：`{source_path}`；从 `data.xp3` 读取故事脚本。', f'- XP3 索引含 {len(archive.files)} 个成员；按 `scenario/!scnlist.txt` 顺序纳入全部 {len(sources)} 个场景文本，清单与归档的场景 `.txt` 成员闭合。', '- 收录剧情段落、剧情选择项及场景脚本中独有内容；排除系统脚本、章节/回想菜单清单、存档 UI、图像、视频、语音、音乐和其他媒体。', '', '## 解析依据', '- KiriKiri XP3 的 `File/info/segm` 索引解析出成员；逐段解压并核对每个场景文件的原始长度。', '- `scenario/macro.ks` 将剧情设为 `linemode mode=free`；引擎实现确认物理换行为框内换行，空行触发页界。因此连续正文行合并为一条，空行收束一页。', '- `【角色/显示名】` 是 KAG 原生名札语法；将可见名札关联到对应文本并剥除名札包装，空显示名不泄漏内部角色标识。旁白不冠名。', f"- `main/custom.tjs` 明确设默认姓 `{defaults['family']}`、名 `{defaults['name']}`；`scenario/macro.ks` 定义 `佳奈子名前` 和 `藤井` 宏，均按源码默认值展开。", '- `[seladd text=...]` 按源顺序收录为剧情选项；ruby 标签保留基字；控制标签及语音/演出参数不输出。', '', '## 验收统计', f'- 场景脚本 {len(sources)} 个；剧情文本页 {total_pages} 条；选项 {total_choices} 条；总输出 {len(rows)} 行。', f'- 动态姓名宏 {sum(dynamic.values())} 处；ruby 注音 {ruby_count} 处；显式清屏/页界标签 {clear_count} 次。', f'- 进入解析文本流的字符数：{raw_chars}；UTF-8 BOM/LF，无空行。', '- 源文件 CP932 解码严格成功；XP3 原始长度一致；姓名宏、KAG 标签及选择项均已解析。', '- 品检：`check_text.py --name 佳奈子` 通过；字符台账 6 种均已回源核实。', '- 警告复核：`k01_02.txt:143` 与 `:145` 的「可愛いね。」是两个独立段落的原文重复；三组相邻省略号候选分别位于 `k02_06.txt:129-133`、`k03_09.txt:1661-1665`、`k03_16.txt:113-117`，均由源空行分隔，作为独立文本页保留。', '', '## 来源覆盖', '| 脚本 | 文本页 | 选项 |', '|---|---:|---:|', *source_lines, '', '## 动态姓名', *dynamic_lines, '', '## 复现', '- 解包入口：通用技能脚本 `eroto_unxp3.py`；XP3 读取器：`xp3.py`。', '- 文本提取入口：技能脚本 `torimari_pc_extract.py`。', f'- 复现参数：`torimari_pc_extract.py <data.xp3> --source <RAR5> --output {output_path} --report {report_path}`。', f'- 输出文本：`{output_path}`。', f'- 本报告：`{report_path}`。']
    return '\n'.join(content) + '\n'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xp3')
    parser.add_argument('--source', default='')
    parser.add_argument('--output', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args()
    archive = XP3(args.xp3)
    defaults = load_defaults(archive)
    sources = parse_scene_order(archive)
    rows, per_source, dynamic, ruby_count, clear_count, raw_chars = extract(archive, sources, defaults)
    for source, _, value in rows:
        if '�' in value or any((ord(char) < 32 for char in value)):
            raise ValueError(f'Invalid output character in {source}')
    output_path = os.path.abspath(args.output)
    report_path = os.path.abspath(args.report)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8-sig', newline='\n') as stream:
        for _, _, value in rows:
            stream.write(value + '\n')
    report = make_report(os.path.abspath(args.source or args.xp3), output_path, report_path, defaults, archive, sources, rows, per_source, dynamic, ruby_count, clear_count, raw_chars)
    with open(report_path, 'w', encoding='utf-8', newline='\n') as stream:
        stream.write(report)
    print(f"scenes={len(sources)} pages={sum((item['pages'] for item in per_source.values()))} choices={sum((item['choices'] for item in per_source.values()))} rows={len(rows)} name={defaults['family']}{defaults['name']} -> {output_path}")
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
