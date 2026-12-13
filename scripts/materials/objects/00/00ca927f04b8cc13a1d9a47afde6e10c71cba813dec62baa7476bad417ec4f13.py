# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Wajin Ibunroku's loaded System-NNN SPT story and choice commands.

Only SPT game text and the ASCII project loading identifiers are read.
Length-prefixed commands, header label tables and local GOSUB calls determine
the order of choice groups. Reviewed private test templates and an explicitly
unused draft are excluded. Different source story events are kept; repeated
calls with the same fixed name and replacing ADV display are folded.
"""
from bisect import bisect_left
from collections import Counter
from datetime import date
from pathlib import Path
import argparse
import hashlib
import json
import pickle
import re
import struct
from _lib.system_nnn import read_script
TITLE = '[PC-JP]倭人異聞録～あさき、ゆめみし～'
NONSTORY = {'sys', 'ASA2_backscript', 'tokusyu1'}
STORY = {'0_kyoutuu', '1_kyoutuu', '2_map', '3_route_giou', '3_route_kuira', '3_route_syuuitirou', '3_route_takatora', '3_route_takeru'}
RUBY = re.compile('#［[０-９0-9]+[^］]*］')
CONTROLS = ('#心', '#猫', '#音')
TEMPLATE_LABELS = {'沙耶＿術など', '殴り＿いろいろ', '祇王の術', '汎用＿結界', '血飛沫', '愁一郎＿焔', '爆発', '汎用攻撃', 'エフェクトテスト・爆発', 'エフェクト・爆発その２'}
TEMPLATE_TEXTS = {'ここに文章を入れるのにゃ', '血飛沫１', '赤い光球＿直線', '赤い光球', '炎の玉っぽい'}
UNUSED_LABEL = '∟ルート分岐・誰の個別にも入っていない\u3000※使わない'
VERSION = 2

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')

def function_spans(script):
    labels = struct.unpack_from('<' + str(script.header[8]) + 'I', script.data, script.header[9] * 4)
    offsets = [c.offset for c in script.commands]
    bounds = sorted(set((x * 4 for x in labels))) + [script.header[9] * 4 - 16]
    spans = {}
    for label, word in enumerate(labels):
        start = word * 4
        end = bounds[bisect_left(bounds, start) + 1]
        first, last = (bisect_left(offsets, start), bisect_left(offsets, end))
        commands = script.commands[first:last]
        assert commands and commands[0].offset == start, (script.path, label)
        assert commands[0].words[1:3] in {(1717960711, 858980432), (1717960711, 858980433)}, (script.path, label, commands[0].words)
        spans[label] = commands
    assert sum((len(spans[label]) for label in {labels.index(x) for x in set(labels)})) == len(script.commands)
    return spans

def load_scripts(root, cache):
    order = [x.strip() for x in (root / 'spt/project.xtx').read_bytes().decode('ascii').splitlines() if x.strip()]
    assert len(order) == len(set(order))
    paths = {p.stem: p for p in (root / 'spt').glob('*.spt')}
    assert set(order) == set(paths) == STORY | NONSTORY, 'Unreviewed project loading version'
    if cache:
        saved = pickle.loads(cache.read_bytes())
        assert saved['root'].resolve() == root.resolve()
        scripts = saved['scripts']
        assert set(scripts) == set(paths)
        saved_hashes = {s['script']: s['sha256'] for s in saved['stats']}
        assert all((hashlib.sha256(paths[k].read_bytes()).hexdigest() == saved_hashes[k] for k in paths)), 'Stale SPT cache'
    else:
        scripts = {k: read_script(p) for k, p in paths.items()}
    return (order, scripts)

def extract(root, output, audit, report, name, cache=None):
    order, scripts = load_scripts(root, cache)
    for key in {'sys', 'ASA2_backscript'}:
        assert not scripts[key].messages, f'Unreviewed story records in {key}'
    system = scripts['tokusyu1']
    assert len(system.messages) == 109
    assert system.strings[1].text == '環境設定のシステムボイス'
    assert system.messages[89].text == '※セーブする時の音声'
    assert system.messages[99].text == '※ロード時の音声'
    rows, mapping, stats, roots, repeat_calls, cycles = ([], [], [], [], [], [])
    counts, macros, source_ops = (Counter(), Counter(), Counter())
    choice_shapes = Counter()
    all_references = []
    ruby_count = 0
    max_raw_row_bytes = 0
    max_body_rows = 0
    five_line_count = 0
    five_line_max_name = 0
    excluded = [dict(script='tokusyu1', kind='system_voice', messages=len(system.messages), reason='Settings, save and load voices and recording annotations')]

    def clean(raw, source):
        nonlocal ruby_count, max_raw_row_bytes, max_body_rows, five_line_count, five_line_max_name
        assert raw and '\r' not in raw.replace('\r\n', '') and ('\n' not in raw.replace('\r\n', '')), source
        raw_lines = raw.split('\r\n')
        max_raw_row_bytes = max(max_raw_row_bytes, *(len(x.encode('cp932')) for x in raw_lines))
        assert all((len(x.encode('cp932')) <= 254 for x in raw_lines)), source
        ruby_count += len(RUBY.findall(raw))
        text = RUBY.sub('', raw)
        macros['#名'] += text.count('#名')
        text = text.replace('#名', name)
        for token in CONTROLS:
            macros[token] += text.count(token)
            text = text.replace(token, '')
        assert '#' not in text, (source, raw)
        lines = text.split('\r\n')
        assert len(lines) <= 5, source
        if len(lines) == 5:
            assert len(lines[0]) <= 11, (source, lines[0])
            five_line_count += 1
            five_line_max_name = max(five_line_max_name, len(lines[0]))
        body_rows = len(lines) - (1 if len(lines) == 5 else 0)
        max_body_rows = max(max_body_rows, body_rows)
        return text.replace('\r\n\u3000', '').replace('\r\n', '')

    def emit(raw, source, kind, path, **fields):
        text = clean(raw, source)
        assert text and '\r' not in text and ('\n' not in text), source
        rows.append(text)
        counts[kind] += 1
        mapping.append(dict(line=len(rows), source=source, kind=kind, call_path=path, **fields))
    for key in sorted(STORY):
        script = scripts[key]
        spans = function_spans(script)
        assert not any((c.words[1:3] == (1717960706, 1431699488) for c in script.commands)), key
        for commands in spans.values():
            start = commands[0].offset
            end = commands[-1].offset + len(commands[-1].words) * 4
            for c in commands:
                if c.words[1:3] == (1717960706, 2684354683):
                    assert len(c.words) == 4 and start <= c.offset + c.words[3] * 4 < end, (key, c.offset)
        expected_messages, expected_choices = ([], [])
        for c in script.commands:
            if len(c.words) < 3 or c.words[1] != 1717960710:
                continue
            op = c.words[2]
            source_ops[hex(op)] += 1
            if op == 572653569:
                assert len(c.words) == 6 and c.words[4] == c.words[3] + 1 and (c.words[5] == 0), (key, c.offset)
                expected_messages.append(c.words[3])
            elif op == 572653574:
                n = c.words[3]
                assert n in {2, 3} and len(c.words) == n + 9, (key, c.offset, c.words)
                assert c.words[-4:] == (2, 0, 0, 0), (key, c.offset, c.words)
                assert all((i < len(script.strings) for i in c.words[4:4 + n]))
                expected_choices.append(c.offset)
                choice_shapes[str((len(c.words), n, c.words[-1]))] += 1
            else:
                assert op in {572653572, 572653573}, (key, c.offset, hex(op))
        assert expected_messages == list(range(len(script.messages))), key
        seen_functions, active, emitted_messages, emitted_choices = (set(), set(), set(), set())
        excluded_messages = set()
        first_line = len(rows) + 1

        def visit(label, path):
            assert label in spans, (key, label)
            if label in active:
                cycles.append(dict(script=key, label=label, path=path))
                return
            if label in seen_functions:
                repeat_calls.append(dict(script=key, label=label, path=path))
                return
            seen_functions.add(label)
            active.add(label)
            for c in spans[label]:
                w = c.words
                if len(w) == 5 and w[1:3] == (1717960706, 1431699465):
                    all_references.append(dict(script=key, caller=label, command=c.offset, target=w[3]))
                    visit(w[3], path + [dict(caller=label, command=hex(c.offset), target=w[3])])
                elif len(w) >= 3 and w[1] == 1717960710:
                    if w[2] == 572653569:
                        r = script.messages[w[3]]
                        assert r.index not in emitted_messages, (key, r.index)
                        emitted_messages.add(r.index)
                        source = f'spt/{key}.spt: command=0x{c.offset:x}; message={r.index}; text=0x{r.offset:x}'
                        emit(r.text, source, 'message', path, script=key, index=r.index, function=label, command=c.offset)
                    elif w[2] == 572653574:
                        assert c.offset not in emitted_choices
                        emitted_choices.add(c.offset)
                        for ordinal, index in enumerate(w[4:4 + w[3]]):
                            r = script.strings[index]
                            source = f'spt/{key}.spt: command=0x{c.offset:x}; choice={ordinal + 1}; string={index}; text=0x{r.offset:x}'
                            emit(r.text, source, 'choice', path, script=key, index=index, function=label, command=c.offset, ordinal=ordinal + 1)
            active.remove(label)
        visit(0, [])
        main_lines = len(rows) - first_line + 1
        all_local_targets = {c.words[3] for c in script.commands if len(c.words) == 5 and c.words[1:3] == (1717960706, 1431699465)}
        for label in spans:
            if label not in seen_functions:
                body = [c for c in spans[label] if len(c.words) == 6 and c.words[1:3] == (1717960710, 572653569)]
                declaration = spans[label][0].words
                entry_name = script.strings[declaration[4]].text
                if body and entry_name in TEMPLATE_LABELS | {UNUSED_LABEL}:
                    assert declaration[2] == 858980432 and label not in all_local_targets, (key, label)
                    assert not any((c.words[1:3] == (1717960710, 572653574) for c in spans[label]))
                    ids = [c.words[3] for c in body]
                    if entry_name in TEMPLATE_LABELS:
                        assert all((script.messages[i].text in TEMPLATE_TEXTS for i in ids)), (key, label)
                        kind = 'unused_effect_template'
                    else:
                        assert key == '1_kyoutuu' and label == 121 and (ids == list(range(3336, 3401))), (key, label)
                        kind = 'explicitly_unused_route_draft'
                    excluded_messages.update(ids)
                    seen_functions.add(label)
                    excluded.append(dict(script=key, function=label, entry_name=entry_name, kind=kind, messages=len(ids), first_message=ids[0], last_message=ids[-1], command_start=spans[label][0].offset, direct_callers=0))
                    continue
                before = len(rows)
                visit(label, [dict(entry=label)])
                if len(rows) != before:
                    roots.append(dict(script=key, label=label, first_line=before + 1, last_line=len(rows)))
        assert not emitted_messages & excluded_messages
        assert emitted_messages | excluded_messages == set(expected_messages), (key, 'message coverage')
        assert emitted_choices == set(expected_choices), (key, 'choice coverage')
        stats.append(dict(script=key, messages=len(script.messages), collected_messages=len(emitted_messages), excluded_messages=len(excluded_messages), commands=len(script.commands), functions=len(spans), choice_groups=len(expected_choices), main_lines=main_lines, first_line=first_line, last_line=len(rows), sha256=hashlib.sha256(script.path.read_bytes()).hexdigest()))
    assert counts['message'] == 24386 and counts['choice'] == 218, dict(counts)
    assert not roots, 'Unreviewed story entry outside the main call closures'
    assert sum((x['messages'] for x in excluded if x['kind'] == 'unused_effect_template')) == 508
    assert sum((x['messages'] for x in excluded if x['kind'] == 'explicitly_unused_route_draft')) == 65
    assert len([x for x in excluded if x['kind'] == 'unused_effect_template']) == 49
    assert len(rows) == counts['message'] + counts['choice']
    audit.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('\n'.join(rows) + '\n', encoding='utf-8-sig', newline='\n')
    summary = dict(title=TITLE, parser_version=VERSION, lines=len(rows), bytes=output.stat().st_size, layout='single', merged_pages=0, counts=dict(counts), name=name, macros=dict(macros), ruby=ruby_count, loaded_scripts=len(order), story_scripts=len(STORY), source_message_records=sum((len(s.messages) for s in scripts.values())), source_order=sorted(STORY), project_order=order, scripts=stats, display_ops=dict(source_ops), choice_shapes=dict(choice_shapes), excluded=excluded, extra_entry_roots=roots, repeated_call_count=len(repeat_calls), recursive_call_count=len(cycles), max_raw_row_bytes=max_raw_row_bytes, max_body_rows=max_body_rows, five_line_count=five_line_count, five_line_max_name=five_line_max_name, sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    write_json(audit / 'summary.json', summary)
    write_json(audit / 'layout.json', dict(pages=[]))
    write_json(audit / 'calls.json', dict(references=all_references, repeats=repeat_calls, cycles=cycles, extra_entries=roots))
    (audit / 'rows.jsonl').write_text(''.join((json.dumps(x, ensure_ascii=False) + '\n' for x in mapping)), encoding='utf-8', newline='\n')
    report.parent.mkdir(parents=True, exist_ok=True)
    skill = Path(__file__).resolve().parent
    python = __import__('os').environ.get('PRETRANS_PATH_8CB478079210', 'input/python.exe')
    report.write_text(f"""---\n作品: "{TITLE}"\n平台: PC-JP\n引擎: System-NNN / NNNLib\n主角: "{name}"\n行数: {len(rows)}\n日期: {date.today().isoformat()}\n---\n\n# {TITLE} 解析报告\n\n- **版式**：单版\n- 成品：`<caller-supplied output>{output.name}`，UTF-8 BOM、LF、无空行，{len(rows):,} 行，{output.stat().st_size:,} 字节。\n- 范围：仅 `.spt` 脚本文字；收录序章、共通、地图剧情、五条路线、各剧情分支及选择。不查看图片、影片、辞典、姓名表、存档、帮助或其他游戏文字。\n- 源目录：`{root.as_posix()}`，与正在运行的 `wajin_asaki.exe` 相同。\n- 成品 SHA-256：`{summary['sha256']}`。\n\n## 解析与调用顺序\n\n全部 11 本 SPT 整文件 XOR FF 后匹配 `SPTHEADER0`；按头部地址表、32 位 word 指令长度和严格 CP932 解码读取消息及引用串。\n消息记录由 `66660006 / 22220001` 引用，各本消息索引在源指令中依次消费一次；指令区、标签表和字符串槽对齐均闭合。\n`project.xtx` 仅读取 ASCII 加载标识，11 本脚本与实际 SPT 集合一致；没有套用前作的脚本排除清单。\n\n本作把剧情主流程、分支包装和正文片段分成带地址表的子程序。原生 `55560009` 将返回地址压栈，再按 header[9] 的标签表跳转；`55560007` 出栈返回。\n提取器递归展开本地调用，按主流程的源指令顺序列出各分支及选择；同一固定姓名、替换型 ADV 显示的源事件只消费一次，字面相同但来源不同的消息保留。\n序章第一组选择在正文消息 517 后出现，不将位于主流程开头的选择定义提前放到开场正文前。\n其余入口按源声明及用途核对；未引用不能单独作为排除理由。全部有效剧情及选择均在各本顶层剧情入口的调用闭包内；跨脚本按 `0_kyoutuu`、`1_kyoutuu`、`2_map`、五条路线编号排序。\n\n85 组文字选择使用 `[N+9,66660006,22220006,N,text_ids×N,数值字段×5]`，其中 N 为 2 或 3。\n原生读取循环只消费 words[4:4+N] 的杂项池引用；末尾 question flag 全为 0，另外五个数值不当作问题或文本索引。\n选项依组内源顺序输出，共 218 行；标签、资源名和未被显示命令引用的杂项串不加入成品。\n\n## 显示、姓名与控制\n\n运行游戏连续验证序章消息 0–5，仅查看指定游戏窗口正文及名札裁切。消息 0、1 各有四行，同次点击显示；后续点击替换旧框。\n消息 3 的 `#名` 在台词中显示为“{name}”，消息 5 的 `#名` 名札也显示为“{name}”；该值直接来自本次脚本显示，没有读取姓名表或存档。\n名札首行关联台词，旁白没有外加姓名，保留匿名及多人名札，不以外部角色真名覆盖。\n只去 `#［Nよみ］` 注音、保留基底文字；去掉 CRLF 排版换行及紧随它的一个全角缩进空格，其余空格保留。\n`#心`、`#猫` 是原生图标类型 50、54，不作为“心”“猫”正文输出。\n本作 5 处 `#音` 未匹配生效图标或颜色控制表；原生解析仍消费控制前缀及后续两字节，未知控制没有可见文字，成品去掉它并保留其后的原文。\n\n原生消息读取 `VA 4FB533–4FB625` 按消息索引取正文并提交等待；显示路径 `VA 5114D5–511579` 对 `22220001/02` 清零行数和旧缓冲。\n本作正文全部为 `22220001`，没有 `22220002/03` 新全屏或追加指令，因此没有多击合并页。\n仅取数值显示配置：`nameWindowFlag/nameFlag/autoNameWindowFlag = 1`、`nameLengthMax = 11`、`fontSize = 24`、`fullMessageNumber = 12`。\n{five_line_count} 条五行源消息全部是短名札加四行正文，最大名札为 {five_line_max_name} 字；其余消息最多四行。源行字节长度最大 {max_raw_row_bytes}，未超过原生每行 254 字节缓存。\n\n## 覆盖与排除\n\n- 源消息记录 25,068；收录正文 24,386，排除 682 条已核实的系统、模板和弃用稿记录。\n- `tokusyu1` 的脚本入口标签为“環境設定のシステムボイス”，存读档区有明确的脚本用途标记；没有按角色名字或字面关键词删剧情。\n- `tokusyu1.spt` 排除 109 条设置、存读档系统语音及录音说明。\n- 排除 49 个未被任何本地 GOSUB 调用的私有演出模板，共 508 条测试记录：474 条“ここに文章を入れるのにゃ”及 34 条血飞沫、光球等效果测试标签。按私有入口、完整调用集合、模板用途及已核实载荷联合判定，未对正文使用词语黑名单。\n- `1_kyoutuu` 标签 121 明确标注“∟ルート分岐・誰の個別にも入っていない\u3000※使わない”，未被剧情调用；排除消息 3336–3400 共 65 条弃用草稿。源内 `▲` 名札、注音制作说明及“※合流へ”均在该弃用稿中，不对有效正文的符号进行全局删除。\n- `sys`、`ASA2_backscript` 没有正文消息记录，只有系统、演出与等待控制。\n- 源消息闭合：24,386 正文 + 109 系统 + 508 演出模板 + 65 弃用稿 = 25,068。\n- 所有 85 组选择均消费一次；最终行数 = 24,386 正文段 + 218 选项 + 0 多段页合并 = {len(rows):,}。\n- 8 本剧情脚本的消息全部已收录或按明确用途排除，集合不交叉；没有非法索引、解码替换、未分类消息、漏提选择或未知显示 opcode。\n\n## 品检\n\n字符台账及最终品检待执行。\n\n## 复现\n\n```powershell\n& '{python}' -B -X utf8 '{(skill / 'wajin_asaki_pc_extract.py').as_posix()}' '{root.as_posix()}' '<caller-supplied output>{output.name}' --audit '<caller-work-directory>' --report '<caller-supplied output>{report.name}' --name '{name}'\n& '{python}' -B -X utf8 '{(skill / 'check_text.py').as_posix()}' '<caller-supplied output>{output.name}' --report '<caller-supplied output>{report.name}' --name '{name}'\n```\n\n正式入口 `scripts/wajin_asaki_pc_extract.py` 复用 `_lib/system_nnn.py`；一次解析生成摘要、源行映射、调用和空多段页映射。\n字符基线位置为 `<caller-supplied output>{output.stem}.charset`。范围外游戏文字不参与提取或姓名求值。\n""", encoding='utf-8', newline='\n')
    print(json.dumps({k: summary[k] for k in ['title', 'lines', 'bytes', 'counts', 'loaded_scripts', 'story_scripts', 'macros', 'ruby', 'merged_pages', 'repeated_call_count', 'recursive_call_count', 'max_raw_row_bytes', 'sha256']}, ensure_ascii=False, indent=2))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--audit', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--name', default='沙耶', help="Name confirmed by this work's script display")
    p.add_argument('--parsed-cache', type=Path, help='Trusted task-local parser cache; checked against source SHA-256')
    a = p.parse_args()
    extract(a.root, a.output, a.audit, a.report, a.name, a.parsed_cache)
if __name__ == '__main__':
    main()
