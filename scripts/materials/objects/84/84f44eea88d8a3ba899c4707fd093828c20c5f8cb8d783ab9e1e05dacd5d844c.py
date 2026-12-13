# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[PC-JP]桜哉：NScripter 文本、名牌、默认姓名与选项提取。"""
import argparse
import json
import os
import re
import ns_extract
SPEAKER_LINE = re.compile('^\\s*#[0-9a-fA-F]{6}【(.*?)】(?:#[0-9a-fA-F]{6})?\\s*$')
PLAIN_SPEAKER_LINE = re.compile('^\\s*【([^】]+)】\\s*$')
COLOR_CODE = re.compile('#[0-9a-fA-F]{6}')
CHOICE_LINE = re.compile('^\\s*csel(?=")', re.IGNORECASE)

def prepare(text):
    lines = []
    speaker_tags = 0
    slash_controls = 0
    speaker_names = set()
    for line in text.splitlines():
        match = SPEAKER_LINE.match(line)
        if match:
            visible_name = COLOR_CODE.sub('', match.group(1))
            speaker_names.add(visible_name)
            line = f'【{visible_name}】'
            speaker_tags += 1
        else:
            plain_name = PLAIN_SPEAKER_LINE.match(line)
            if plain_name:
                speaker_names.add(plain_name.group(1))
        if not line.lstrip().startswith(';') and line.rstrip().endswith('/'):
            line = line.rstrip()[:-1]
            slash_controls += 1
        lines.append(line)
    prepared = '\n'.join(lines)
    choice_lines = sum((bool(CHOICE_LINE.match(line)) for line in lines))
    prepared = re.sub('(?im)^(\\s*csel)(?=")', '\\1 ', prepared)
    return (prepared, speaker_tags, choice_lines, slash_controls, speaker_names)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('game_dir')
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    script_path = ns_extract.find_script(args.game_dir)
    if not script_path:
        raise SystemExit(f'nscript.dat not found: {args.game_dir}')
    text, decode_mode = ns_extract.decode_dat(script_path)
    if text is None:
        raise SystemExit(f'could not decode nscript.dat: {script_path}')
    prepared, speaker_tags, choice_lines, slash_controls, speaker_names = prepare(text)
    clickstr = ns_extract.find_clickstr(prepared)
    result = ns_extract.parse(prepared, keep_names=True, mode='dual', clk=clickstr)
    lines = ns_extract.render(result)
    if choice_lines != 8 or len(result.opts) != 14 or slash_controls != 219:
        raise SystemExit('unexpected choice or slash-control counts')
    name1_count = sum((line.count('$name1') for line in lines))
    name2_count = sum((line.count('$name2') for line in lines))
    expanded_speakers = {name.replace('$name1', '九条').replace('$name2', '茜') for name in speaker_names}
    normalized_lines = []
    for line in lines:
        line = line.replace('$name1', '九条').replace('$name2', '茜')
        for name in sorted(expanded_speakers, key=len, reverse=True):
            prefix = f'【{name}】'
            if line.startswith(prefix):
                line = name + line[len(prefix):]
                break
        normalized_lines.append(line)
    lines = normalized_lines
    if any(('$name1' in line or '$name2' in line for line in lines)):
        raise SystemExit('unresolved protagonist name macro remains')
    out_path = os.path.abspath(args.out)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, 'w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join((line for line in lines if line.strip())) + '\n')
    print(json.dumps({'decode': decode_mode, 'script': os.path.basename(script_path), 'source_lines': len(text.splitlines()), 'speaker_tags': speaker_tags, 'choice_commands': choice_lines, 'choices': len(result.opts), 'slash_controls': slash_controls, 'boxes': result.stats['boxes'], 'multi_boxes': result.stats['multi_boxes'], 'name1_expansions': name1_count, 'name2_expansions': name2_count, 'rows': len(lines), 'out': out_path}, ensure_ascii=False))
if __name__ == '__main__':
    main()
