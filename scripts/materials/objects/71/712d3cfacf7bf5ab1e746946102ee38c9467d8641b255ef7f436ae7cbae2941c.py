"""Extract text from AST ARC2 scripts unpacked with GARbro."""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path, PurePosixPath
TAG_RE = re.compile('<([A-Z][A-Z0-9_]*)(\\b[^>]*)>', re.IGNORECASE)
ATTRIBUTE_RE = re.compile('([A-Z][A-Z0-9_]*)\\s*=\\s*"([^"]*)"', re.IGNORECASE)
KEYWORD_TAG = re.compile('^\\s*KEYWORD\\s*$', re.IGNORECASE)

def attributes(text: str) -> dict[str, str]:
    return {match.group(1).upper(): match.group(2) for match in ATTRIBUTE_RE.finditer(text)}

def safe_script_path(root: Path, current: PurePosixPath, source: str) -> PurePosixPath:
    source = source.replace('\\', '/')
    target = PurePosixPath(current.parent, source)
    parts = []
    for part in target.parts:
        if part in ('', '.'):
            continue
        if part == '..':
            if not parts:
                raise ValueError(f'script include escapes archive root: {current} -> {source}')
            parts.pop()
        else:
            parts.append(part)
    relative = PurePosixPath(*parts)
    if not root.joinpath(*relative.parts).is_file():
        raise FileNotFoundError(f'missing script include: {current} -> {relative}')
    return relative

def strip_comment(line: str) -> str:
    in_tag = False
    in_quote = False
    for index, character in enumerate(line):
        if character == '"' and in_tag:
            in_quote = not in_quote
        elif character == '<' and (not in_tag):
            in_tag = True
        elif character == '>' and in_tag and (not in_quote):
            in_tag = False
        elif character == ';' and (not in_tag):
            return line[:index].rstrip()
    return line

def extract(root: Path) -> tuple[list[str], dict[str, object]]:
    root = root.resolve()
    scripts = {path.relative_to(root).as_posix().lower(): path for path in root.rglob('*.adv')}
    if 'mainscript.adv' not in scripts:
        raise FileNotFoundError(f'mainscript.adv not found under {root}')
    output: list[str] = []
    visited: list[str] = []
    visited_set: set[str] = set()
    message_count = 0
    option_count = 0
    speaker_counts: dict[str, int] = {}
    keyword_counts: dict[str, int] = {}

    def emit_message(buffer: list[str], speaker: str | None) -> None:
        nonlocal message_count
        text = ''.join(buffer).strip()
        buffer.clear()
        if not text:
            return
        if speaker:
            output.append(speaker + text)
            speaker_counts[speaker] = speaker_counts.get(speaker, 0) + 1
        else:
            output.append(text)
        message_count += 1

    def visit(relative: PurePosixPath) -> None:
        nonlocal option_count
        key = relative.as_posix().lower()
        if key in visited_set:
            return
        visited_set.add(key)
        visited.append(relative.as_posix())
        path = scripts.get(key)
        if path is None:
            raise FileNotFoundError(f'script not indexed: {relative}')
        source_text = path.read_bytes().decode('cp932', 'strict')
        buffer: list[str] = []
        speaker: str | None = None

        def add_text(fragment: str) -> None:
            if fragment.lstrip().startswith(';'):
                return
            buffer.append(fragment)
        for raw_line in source_text.splitlines():
            line = strip_comment(raw_line).strip()
            if not line or line.startswith(';'):
                continue
            cursor = 0
            for match in TAG_RE.finditer(line):
                add_text(line[cursor:match.start()])
                tag = match.group(1).upper()
                attrs = attributes(match.group(2))
                if tag == 'KEYWORD':
                    keyword = attrs.get('KEYWORD', '')
                    keyword_counts[keyword] = keyword_counts.get(keyword, 0) + 1
                    if keyword:
                        buffer.append(f'〈{keyword}〉')
                elif tag == 'WINDOW':
                    emit_message(buffer, speaker)
                    speaker = attrs.get('NAME')
                    if speaker == '主人公の名前':
                        speaker = '美優'
                elif tag == 'CLEAR':
                    emit_message(buffer, speaker)
                    speaker = None
                elif tag == 'EXIT':
                    emit_message(buffer, speaker)
                    if key == 'mainscript.adv':
                        return
                elif tag == 'SELECT':
                    emit_message(buffer, speaker)
                    choice = attrs.get('TEXT', '').strip()
                    if choice:
                        output.append(choice)
                        option_count += 1
                elif tag == 'SCRIPT':
                    emit_message(buffer, speaker)
                    source = attrs.get('SRC')
                    if source:
                        visit(safe_script_path(root, relative, source))
                    speaker = None
                cursor = match.end()
            trailing = line[cursor:]
            if not trailing.lstrip().startswith(';'):
                add_text(trailing)
        emit_message(buffer, speaker)
    visit(PurePosixPath('mainscript.adv'))
    return (output, {'scripts_found': len(scripts), 'scripts_visited': len(visited), 'script_order': visited, 'messages': message_count, 'options': option_count, 'output_lines': len(output), 'speakers': speaker_counts, 'keywords': keyword_counts})

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scripts', type=Path, help='Directory containing GARbro-extracted .adv files')
    parser.add_argument('output', type=Path)
    parser.add_argument('--stats', type=Path)
    args = parser.parse_args()
    lines, stats = extract(args.scripts)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text('\n'.join(lines) + '\n', encoding='utf-8-sig', newline='\n')
    if args.stats:
        args.stats.parent.mkdir(parents=True, exist_ok=True)
        args.stats.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in stats.items() if key != 'script_order'}, ensure_ascii=True))
if __name__ == '__main__':
    main()
