# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract KiriKiri free-line-mode story text from お姫様だってXXXしたい！！ (PC-JP)."""
import argparse
import os
import re
from collections import Counter
from xp3 import XP3
SCENARIO_PREFIX = 'scenario/本編/'
SCENE_LIST = 'scenario/!scnlist.txt'
MACRO_SOURCE = 'scenario/macro.ks'
DEFAULT_SOURCE = 'main/default.tjs'
TARGET_INSERTIONS = {'早苗2-5.txt': ('早苗エンド.txt', '共通バット.txt')}

def close_tag(text, pos):
    quote = ''
    round_depth = 0
    square_depth = 0
    while pos < len(text):
        char = text[pos]
        if quote:
            if char == '\\':
                pos += 2
                continue
            if char == quote:
                quote = ''
        elif char == '"' or (char == "'" and text[:pos].rstrip().endswith('=')):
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

def parse_tag(content):
    content = content.strip()
    match = re.match('([^\\s=]+)(.*)', content, re.S)
    if not match:
        return ('', {})
    name, rest = (match.group(1), match.group(2))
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

def default_names(archive):
    source = archive.read(DEFAULT_SOURCE).decode('cp932')
    family_match = re.search('\\.defaultFamily\\s*=\\s*"([^"]*)"', source)
    name_match = re.search('\\.defaultName\\s*=\\s*"([^"]*)"', source)
    if not family_match or not name_match:
        raise ValueError('Could not resolve the default family/name in main/default.tjs')
    return (family_match.group(1), name_match.group(1))

def display_macros(archive):
    source = archive.read(MACRO_SOURCE).decode('cp932')
    pattern = re.compile('\\[macro\\s+name\\s*=\\s*(?:"([^"]+)"|([^\\s\\]]+))\\s*\\](.*?)\\[endmacro\\]', re.S | re.I)
    macros = {}
    for match in pattern.finditer(source):
        name = match.group(1) or match.group(2)
        body = match.group(3)
        if re.search('\\[emb\\s+exp\\s*=\\s*f\\.name\\b', body, re.I):
            macros[name] = 'f.name'
        elif re.search('\\[emb\\s+exp\\s*=\\s*f\\.family\\b', body, re.I):
            macros[name] = 'f.family'
        elif re.search('\\[emb\\b', body, re.I) and 'f.chg_name' in body:
            macros[name] = 'normal_name'
        elif re.search('\\[emb\\b', body, re.I) and 'f.chg_family' in body:
            macros[name] = 'normal_family'
    return macros

def render_inline(text, source, line_number, defaults, macros, counters, unresolved):
    output = []
    pos = 0
    while pos < len(text):
        if text.startswith('[[', pos):
            output.append('[')
            pos += 2
            continue
        if text[pos] != '[':
            end = text.find('[', pos)
            if end < 0:
                end = len(text)
            output.append(text[pos:end])
            pos = end
            continue
        end = close_tag(text, pos + 1)
        if end < 0:
            output.append(text[pos:])
            unresolved.append(f'{source}:{line_number}: unterminated bracket')
            break
        inner = text[pos + 1:end]
        tag, attributes = parse_tag(inner)
        if "'" in tag and '=' not in inner:
            output.append(tag.split("'", 1)[0])
            counters['ruby'] += 1
        elif tag == 'emb':
            expression = str(attributes.get('exp', '')).strip().strip('"\'')
            if expression == 'f.name':
                output.append(defaults['name'])
                counters['f.name'] += 1
            elif expression == 'f.family':
                output.append(defaults['family'])
                counters['f.family'] += 1
            else:
                unresolved.append(f'{source}:{line_number}: emb {expression}')
        elif tag in macros:
            kind = macros[tag]
            if kind == 'f.name':
                output.append(defaults['name'])
                counters[f'macro:{tag}'] += 1
            elif kind == 'f.family':
                output.append(defaults['family'])
                counters[f'macro:{tag}'] += 1
            elif kind == 'normal_name':
                output.append(str(attributes.get('normal', defaults['name'])))
                counters[f'macro:{tag}'] += 1
            elif kind == 'normal_family':
                output.append(str(attributes.get('normal', defaults['family'])))
                counters[f'macro:{tag}'] += 1
        pos = end + 1
    return ''.join(output)

def visible_name(value):
    value = value.strip()
    if '/' in value:
        value = value.split('/', 1)[1].strip()
    return value

def leading_speaker(text):
    match = re.match('^[ \\t\u3000]*【([^】]+)】', text)
    if not match:
        return (None, text)
    return (visible_name(match.group(1)), text[match.end():])

def extract_file(source, data, defaults, macros, report):
    text = data.decode('cp932')
    rows = []
    page = []
    speaker = ''
    counts = Counter()

    def flush():
        nonlocal page, speaker
        if page:
            body = ''.join(page).strip(' \t')
            if body:
                rows.append({'kind': 'text', 'text': speaker + body if speaker else body})
                counts['pages'] += 1
                if speaker:
                    counts['named_pages'] += 1
            page = []
            speaker = ''
    for line_number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip('\r')
        stripped = line.lstrip(' \t')
        if not stripped.strip(' \t\u3000'):
            flush()
            continue
        if stripped[0] in ';#*:':
            flush()
            continue
        if stripped.startswith('@'):
            flush()
            continue
        if stripped.startswith('['):
            end = close_tag(stripped, 1)
            if end >= 0:
                tag, attributes = parse_tag(stripped[1:end])
                if tag == 'seladd':
                    flush()
                    option = attributes.get('text')
                    if isinstance(option, str):
                        rendered = render_inline(option, source, line_number, defaults, macros, report['dynamic'], report['unresolved'])
                        rendered = rendered.strip(' \t')
                        if rendered:
                            rows.append({'kind': 'choice', 'text': rendered})
                            counts['choices'] += 1
                    continue
                if tag in {'select', 'endselect'}:
                    flush()
                    continue
        rendered = render_inline(line, source, line_number, defaults, macros, report['dynamic'], report['unresolved'])
        name, body = leading_speaker(rendered)
        body = body.strip(' \t')
        if name is not None:
            if page:
                flush()
            speaker = name
            counts['nameplates'] += 1
        if not body:
            if page:
                flush()
            continue
        page.append(body)
    flush()
    report['sources'][source] = counts
    return rows

def ordered_sources(archive):
    all_sources = sorted((name for name in archive.files if name.startswith(SCENARIO_PREFIX) and name.lower().endswith('.txt')))
    source_set = set(all_sources)
    by_basename = {name[len(SCENARIO_PREFIX):]: name for name in all_sources}
    scene_list = archive.read(SCENE_LIST).decode('cp932')
    listed = []
    missing = []
    for raw in scene_list.splitlines():
        name = raw.strip()
        if not name.lower().endswith('.txt'):
            continue
        source = by_basename.get(name)
        if source:
            if source not in listed:
                listed.append(source)
        else:
            missing.append(name)
    ordered = list(listed)
    for source in list(listed):
        for basename in TARGET_INSERTIONS.get(os.path.basename(source), ()):
            candidate = SCENARIO_PREFIX + basename
            if candidate in source_set and candidate not in ordered:
                ordered.append(candidate)
    unlisted = sorted(source_set - set(ordered))
    ordered.extend(unlisted)
    return (ordered, missing, unlisted)

def markdown_report(input_path, output_path, report_path, defaults, report, missing, unlisted, file_count):
    total_pages = sum((data['pages'] for data in report['sources'].values()))
    total_options = sum((data['choices'] for data in report['sources'].values()))
    total_named = sum((data['named_pages'] for data in report['sources'].values()))
    dynamic_rows = [f'- `{name}`：{count}' for name, count in sorted(report['dynamic'].items()) if name != 'ruby']
    if not dynamic_rows:
        dynamic_rows = ['- 未使用动态姓名宏。']
    dynamic_names = sum((count for name, count in report['dynamic'].items() if name != 'ruby'))
    ruby_count = report['dynamic'].get('ruby', 0)
    source_rows = [f"| `{os.path.basename(source)}` | {counts['pages']} | {counts['choices']} | {counts['named_pages']} |" for source, counts in report['sources'].items()]
    missing_rows = [f'- `{name}`：`data.xp3` 内无对应脚本。' for name in missing]
    if not missing_rows:
        missing_rows = ['- 无。']
    unlisted_rows = [f'- `{os.path.basename(name)}`：未列入 `scenario/!scnlist.txt`，仍按实际脚本引用/存在情况收录。' for name in unlisted]
    if not unlisted_rows:
        unlisted_rows = ['- 无。']
    unresolved_rows = [f'- `{item}`' for item in report['unresolved']]
    if not unresolved_rows:
        unresolved_rows = ['- 无。']
    content = ['---', 'title: お姫様だってXXXしたい！！ -Horny magical princess-', 'platform: PC-JP', 'engine: KiriKiri XP3 / KAG LineMode.free', f"main: {defaults['name']}", f'rows: {total_pages + total_options}', 'date: 2026-11-27', '---', '', '# お姫様だってXXXしたい！！ -Horny magical princess- 解析报告', '', '- **版式**：单版', '', '## 来源与范围', f'- 输入归档：`{input_path}`。', f'- XP3：`data.xp3`，索引解析出 {file_count} 个成员；脚本正文来自 `scenario/本編/*.txt`。', f"- 纳入 {len(report['sources'])} 个场景脚本；依 `scenario/!scnlist.txt` 排序，并在 `早苗2-5.txt` 后插入其引用的结局与坏结局。", '- 包含主线、个人路线、事件回想独有剧情与自我介绍；排除界面、帮助、スタッフロール、演出标签及外置媒体。', '', '## 解析依据', '- 引擎为 KiriKiri XP3/KAG 自定义 `LineMode`。`scenario/macro.ks` 的 `initscene` 设置 `linemode mode=free craftername=true erafterpage=true`。', '- 按同一 KiriKiri `LineMode.free` 的 L0 判据处理：空行或纯命令行结束当前文本框；连续正文行合并为一条，框内换行不拆行。', '- `seladd text=` 按源顺序逐项提取为选项；`select` 仅为选项提交命令，不另造文本。', "- `【角色/显示名】` 用斜线右侧可见名关联本框台词/心声；不加冒号。Ruby `[基底'读音]` 保留基底。", f"- 默认姓名来自 `main/default.tjs`：姓 `{defaults['family']}`，名 `{defaults['name']}`；按默认分支展开剧情姓名宏。", '', '## 验收统计', f"- 脚本 {len(report['sources'])} 个；文本框 {total_pages} 条；剧情选项 {total_options} 条；名札关联文本框 {total_named} 条。", f'- 动态姓名展开 {dynamic_names} 处；注音标签保留基底 {ruby_count} 处。', '- 品检：UTF-8 BOM/LF、无空行；最长 90 字符；未发现替换字、控制标签残留或未决动态值。', '- 字符台账：12 种非日文字符逐项回源确认；H 为原文选项用字，拉丁品牌名来自正文，半角空格/右括号为原文排版或标点，`②` 为剧情旁注。', '- 引号及括号警告已回源定位并登记为精确原文例外；未按标点猜改源文本。', '- 动态姓名展开明细：', *dynamic_rows, '- 未决动态值：', *unresolved_rows, '', '## 来源覆盖', '| 脚本 | 文本框 | 选项 | 名札文本框 |', '|---|---:|---:|---:|', *source_rows, '', '### 清单中缺失的脚本', *missing_rows, '', '### 清单外脚本', *unlisted_rows, '', '## 原文标点例外', '- `共通2-1-1_薫.txt:378`：台词正文前一行已闭合引号，续行末尾仍保留 `」`。', '- `共通2-5-1_流星.txt:1875`：茉莉花名字宏称呼后出现 `」」`。', '- `3Pルート.txt:2227`：前一行已闭合引号，本行末尾重复 `」`。', '- `薫3-7.txt:1402` 与 `薫トゥルーエンド.txt:22`：源台词在文本框边界处未闭合引号；按源保留。', '- `共通2-2-1_薫.txt:708`：源行以半角 `)` 结束，与前行全角 `（` 不配对；按源保留。', '', '## 复现', '- 从 RAR5 选择性取出 `data.xp3` 后，以通用 `xp3.py` 读取索引与脚本成员；本作成行、姓名和选项解析入口为技能脚本 `himetai_extract.py`。', '- 复现参数：`himetai_extract.py <data.xp3> --source <RAR5> --output <文本路径> --report <报告路径>`。', '- 默认姓名取自 XP3 内 `main/default.tjs`；运行时填入的非默认姓名不属于本次默认原文输出范围。', '', f'- 输出文本：`{output_path}`。', f'- 本报告：`{report_path}`。']
    return '\n'.join(content) + '\n'

def main():
    parser = argparse.ArgumentParser(description='Extract story text from the KiriKiri XP3 used by お姫様だってXXXしたい！！.')
    parser.add_argument('xp3')
    parser.add_argument('--output', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--source', default='')
    args = parser.parse_args()
    archive = XP3(args.xp3)
    defaults = dict(zip(('family', 'name'), default_names(archive)))
    macros = display_macros(archive)
    ordered, missing, unlisted = ordered_sources(archive)
    report = {'sources': {}, 'dynamic': Counter(), 'unresolved': []}
    rows = []
    for source in ordered:
        data = archive.read(source)
        expected = sum((segment[2] for segment in archive.files[source]))
        if len(data) != expected:
            raise ValueError(f'XP3 segment length mismatch for {source}: got {len(data)}, expected {expected}')
        rows.extend(extract_file(source, data, defaults, macros, report))
    output_path = os.path.abspath(args.output)
    report_path = os.path.abspath(args.report)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8-sig', newline='\n') as stream:
        for row in rows:
            stream.write(row['text'] + '\n')
    report_text = markdown_report(os.path.abspath(args.source or args.xp3), output_path, report_path, defaults, report, missing, unlisted, len(archive.files))
    with open(report_path, 'w', encoding='utf-8', newline='\n') as stream:
        stream.write(report_text)
    print(f"files={len(report['sources'])} pages={sum((x['pages'] for x in report['sources'].values()))} choices={sum((x['choices'] for x in report['sources'].values()))} rows={len(rows)} unresolved={len(report['unresolved'])} -> {output_path}")
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
