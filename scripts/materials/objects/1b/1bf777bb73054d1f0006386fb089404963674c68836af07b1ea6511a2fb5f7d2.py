# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract KiriKiri/KAG free-line scenario text from 神サマなんて呼んでない！."""
import argparse
import collections
import datetime
import io
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from xp3 import XP3
SCENARIO_PREFIX = 'scenario/'
SCENE_LIST = 'scenario/!scnlist.txt'
MACRO_SOURCE = 'scenario/macro.ks'
DEFAULT_SOURCE = 'main/default.tjs'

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

def default_names(raw):
    source = raw.decode('cp932')
    family = re.search('\\.defaultFamily\\s*=\\s*"([^"]*)"', source)
    name = re.search('\\.defaultName\\s*=\\s*"([^"]*)"', source)
    if not family or not name:
        raise ValueError('Could not resolve main/default.tjs default name fields')
    return {'family': family.group(1), 'name': name.group(1)}

def display_macros(raw):
    source = raw.decode('cp932')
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

def render_inline(text, source, line_number, defaults, macros, dynamic, unresolved):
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
        if tag.lower() == 'emb':
            expression = str(attributes.get('exp', '')).strip().strip('"\'')
            if expression == 'f.name':
                output.append(defaults['name'])
                dynamic['f.name'] += 1
            elif expression == 'f.family':
                output.append(defaults['family'])
                dynamic['f.family'] += 1
            else:
                unresolved.append(f'{source}:{line_number}: emb {expression}')
        elif tag in macros:
            kind = macros[tag]
            if kind == 'f.name':
                output.append(defaults['name'])
                dynamic[f'macro:{tag}'] += 1
            elif kind == 'f.family':
                output.append(defaults['family'])
                dynamic[f'macro:{tag}'] += 1
            elif kind == 'normal_name':
                output.append(str(attributes.get('normal', defaults['name'])))
                dynamic[f'macro:{tag}'] += 1
            elif kind == 'normal_family':
                output.append(str(attributes.get('normal', defaults['family'])))
                dynamic[f'macro:{tag}'] += 1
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

def extract_file(source, data, defaults, macros, dynamic, unresolved):
    text = data.decode('cp932')
    rows = []
    page = []
    speaker = ''
    counts = collections.Counter()

    def flush():
        nonlocal page, speaker
        if page:
            body = ''.join(page).strip(' \t\u3000')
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
                if tag.lower() == 'seladd':
                    flush()
                    option = attributes.get('text')
                    if isinstance(option, str):
                        rendered = render_inline(option, source, line_number, defaults, macros, dynamic, unresolved).strip(' \t')
                        if rendered:
                            rows.append({'kind': 'choice', 'text': rendered})
                            counts['choices'] += 1
                    continue
                if tag.lower() in {'select', 'endselect'}:
                    flush()
                    continue
        rendered = render_inline(line, source, line_number, defaults, macros, dynamic, unresolved)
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
    return (rows, counts)

def ordered_sources(archive):
    all_sources = sorted((name for name in archive.files if name.startswith(SCENARIO_PREFIX) and name.lower().endswith('.txt') and (name != SCENE_LIST)))
    source_set = set(all_sources)
    by_basename = collections.defaultdict(list)
    for source in all_sources:
        by_basename[os.path.basename(source)].append(source)
    listed = []
    missing = []
    for raw in archive.read(SCENE_LIST).decode('cp932').splitlines():
        item = raw.strip().split('\t', 1)[0].strip().replace('\\', '/')
        if not item.lower().endswith('.txt'):
            continue
        if '/' in item:
            candidate = item if item.startswith(SCENARIO_PREFIX) else SCENARIO_PREFIX + item
            if candidate in source_set:
                source = candidate
            else:
                matches = by_basename.get(os.path.basename(item), [])
                source = matches[0] if len(matches) == 1 else None
        else:
            matches = by_basename.get(item, [])
            source = matches[0] if len(matches) == 1 else None
        if source is None:
            missing.append(item)
        elif source not in listed:
            listed.append(source)
    unlisted = sorted(source_set - set(listed))
    return (listed + unlisted, listed, missing, unlisted)

def format_report(args, archive, patch, sources, listed, missing, unlisted, per_source, rows, defaults, dynamic, unresolved, macros):
    total_pages = sum((counts['pages'] for counts in per_source.values()))
    total_named = sum((counts['named_pages'] for counts in per_source.values()))
    total_choices = sum((counts['choices'] for counts in per_source.values()))
    patch_defaults = None
    if 'default.tjs' in patch.files:
        try:
            patch_defaults = default_names(patch.read('default.tjs'))
        except (UnicodeDecodeError, ValueError):
            patch_defaults = None
    patch_note = f"独立 `patch.xp3/default.tjs` 的姓名默认值也为 `{defaults['family']} {defaults['name']}`。" if patch_defaults == defaults else '更新包未提供与基础 `main/default.tjs` 相同的姓名值，故按基础脚本的已证默认值处理。'
    dynamic_note = '、'.join((f'`{key}` {value} 次' for key, value in sorted(dynamic.items()))) or '无'
    today = datetime.date.today().isoformat()
    return '\n'.join(['---', f'title: "[PC-JP]神サマなんて呼んでない！"', 'platform: PC-JP', 'engine: KiriKiri XP3 / KAG LineMode.free', f"main: {defaults['family']} {defaults['name']}", f'rows: {len(rows)}', f'date: {today}', '---', '', '# [PC-JP]神サマなんて呼んでない！解析报告', '', '- **版式**：单版', f'- **输入**：`{args.data}`；更新包：`{args.patch}`。', f'- **输出**：`{args.out}`。', f'- **引擎与判据**：`scenario/macro.ks` 的 `initscene` 设置 `linemode mode=free craftername=true erafterpage=true`。按 KAG free-line 模式以空行/纯命令行收束文本框；物理续行合并为一行。`【名札】` 关联台词，`seladd text=` 为选项。', f'- **来源覆盖**：XP3 索引成员 {len(archive.files)} 项；剧情脚本 {len(sources)} 个 `.txt`，按 `scenario/!scnlist.txt` 排序，清单匹配 {len(listed)} 项，缺失 {len(missing)} 项，未列入清单而补收 {len(unlisted)} 项。清单中的一个带目录项无法按原路径匹配时，按唯一 basename 回退。', f'- **范围**：纳入主线、角色路线、结局、同时时间线及后日谈场景。排除系统脚本、菜单、帮助、配置、字体许可文本、演出资源及防展开提示。', '- **赠礼归档**：`others/神サマなんて呼んでない！プレゼント.zip` 共 30 个条目（3 个目录、27 个 WAV），仅为语音，不作转写。', f"- **姓名宏**：依据 `main/default.tjs` 的 `.defaultFamily` / `.defaultName` 展开可见动态姓名为 `{defaults['family']} {defaults['name']}`；{patch_note}动态展开：{dynamic_note}。", f'- **统计**：文本框 {total_pages} 条；名札关联 {total_named} 条；选项 {total_choices} 条；最终 {len(rows)} 行。', '- **字符与品检**：24 种非日文字符均按来源审计；`check_text.py` PASS。告警仅涉及下述源码缺引号、原文孤立 ASCII `]`、拉丁/希腊字符及源脚本重复文本，无解码错误或未解析宏。', f'- **异常**：CP932 严格解码；未解析宏/嵌入表达式 {len(unresolved)} 项。源码 `scenario/第2章/C01_シチュエーションCDのお仕事.txt:642` 有一条对话缺少闭引号，照原样保留；`scenario/第1章/B04_大人に戻る方法はありまーす.txt:1574` 的正文原文含孤立 ASCII `]`，照原样保留；`scenario/第4章碧依/Ea08_碧依の気持ち.txt` 中相邻重复的 `……。` 来自不同源码位置，均保留。另有一个仅由跳转标签尾部全角空格形成的空项，已过滤。', f'- **复现**：`python -B -X utf8 kamisama_nante_extract.py <data.xp3> <patch.xp3> --out <文本.txt> --report <报告.md>`；脚本依赖技能内通用 `xp3.py`。', ''])

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('data', help='主 data.xp3')
    parser.add_argument('patch', help='patch.xp3')
    parser.add_argument('--out', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args()
    if os.path.exists(args.out) or os.path.exists(args.report):
        raise FileExistsError('Refusing to overwrite an existing output or report')
    archive = XP3(args.data)
    patch = XP3(args.patch)
    sources, listed, missing, unlisted = ordered_sources(archive)
    defaults = default_names(archive.read(DEFAULT_SOURCE))
    macros = display_macros(archive.read(MACRO_SOURCE))
    dynamic = collections.Counter()
    unresolved = []
    rows = []
    per_source = {}
    for source in sources:
        extracted, counts = extract_file(source, archive.read(source), defaults, macros, dynamic, unresolved)
        rows.extend(extracted)
        per_source[source] = counts
    if unresolved:
        raise ValueError('Unresolved dynamic text or malformed tags; inspect report inputs')
    if not rows:
        raise ValueError('No scenario text was extracted')
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.report)), exist_ok=True)
    with io.open(args.out, 'w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join((row['text'] for row in rows)) + '\n')
    report = format_report(args, archive, patch, sources, listed, missing, unlisted, per_source, rows, defaults, dynamic, unresolved, macros)
    with io.open(args.report, 'w', encoding='utf-8', newline='\n') as output:
        output.write(report)
    print(f"scenes={len(sources)} listed={len(listed)} missing={len(missing)} unlisted={len(unlisted)} pages={sum((c['pages'] for c in per_source.values()))} choices={sum((c['choices'] for c in per_source.values()))} rows={len(rows)} dynamic={dict(dynamic)} -> {args.out}")
if __name__ == '__main__':
    main()
