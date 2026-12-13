"""Scared Rider Xechs Rev: non-executing Lua literal reader."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows
import os, re

MAIN_SEI = "麻黄"

MAIN_MEI = "アキラ"

def read_text(path):
    b = Path(path).read_bytes()
    if b.startswith(b"\xef\xbb\xbf"):
        b = b[3:]
    return b.decode("utf-8")

def skip_ws(t, i):
    while i < len(t) and t[i] in " \t\r\n":
        i += 1
    return i

def parse_string(t, i):
    """return (value, next_index) for a lua string literal at i."""
    if t.startswith("[[", i):
        j = t.find("]]", i + 2)
        if j < 0:
            raise ValueError("unterminated long string")
        s = t[i + 2:j]
        if s.startswith("\r\n"):
            s = s[2:]
        elif s[:1] == "\n":
            s = s[1:]
        return s, j + 2
    q = t[i]
    j = i + 1
    out = []
    while j < len(t):
        c = t[j]
        if c == "\\":
            if j + 1 >= len(t):
                raise ValueError("trailing Lua string escape")
            nxt = t[j + 1]
            m = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "'": "'", "\\": "\\"}
            if nxt in m:
                out.append(m[nxt]); j += 2; continue
            out.append(nxt); j += 2; continue
        if c == q:
            return "".join(out), j + 1
        out.append(c); j += 1
    raise ValueError("unterminated string")

LONG_OPEN = re.compile(r"\[(=*)\[")

def mask_comments(t):
    """replace lua comments by spaces (offsets & newlines preserved)."""
    out = list(t)
    i = 0
    n = len(t)
    while i < n:
        c = t[i]
        if c in "\"'":
            try:
                _, i = parse_string(t, i)
            except ValueError:
                i += 1
            continue
        if t.startswith("--", i):
            m = LONG_OPEN.match(t, i + 2)
            if m:
                close = "]" + m.group(1) + "]"
                j = t.find(close, i + 2)
                j = n if j < 0 else j + len(close)
            else:
                j = t.find("\n", i)
                j = n if j < 0 else j
            for k in range(i, j):
                if out[k] != "\n":
                    out[k] = " "
            i = j
            continue
        if c == "[":
            m = LONG_OPEN.match(t, i)
            if m:
                close = "]" + m.group(1) + "]"
                j = t.find(close, i + 2)
                i = n if j < 0 else j + len(close)
                continue
        i += 1
    return "".join(out)

def parse_args(t, i):
    """t[i] == '(' ; return (list of arg tokens, index after ')')."""
    assert t[i] == "("
    i += 1
    args = []
    while True:
        i = skip_ws(t, i)
        if i >= len(t):
            raise ValueError("Unterminated Lua call")
        if t[i] == ")":
            return args, i + 1
        if t[i] in "\"'[":
            try:
                v, i = parse_string(t, i)
                args.append(("str", v))
            except ValueError:
                raise
        else:
            st = i
            depth = 0
            while i < len(t):
                c = t[i]
                if c in "([{":
                    depth += 1
                elif c in ")]}":
                    if depth == 0:
                        if c == ")":
                            break
                        i += 1
                        continue
                    depth -= 1
                elif c == "," and depth == 0:
                    break
                i += 1
            args.append(("raw", t[st:i].strip()))
        i = skip_ws(t, i)
        if i < len(t) and t[i] == ",":
            i += 1
            continue

CALL_RE = re.compile(r"(?m)^[ \t]*([A-Za-z_]\w*)[ \t]*\(")

TEXT_OPS = {"Msg", "stMsg", "MsgSelect"}

def iter_calls(path):
    raw = read_text(path)
    t = mask_comments(raw)
    for m in CALL_RE.finditer(t):
        name = m.group(1)
        if name not in TEXT_OPS:
            continue
        try:
            args, _ = parse_args(raw, m.end() - 1)
        except ValueError as error:
            raise ValueError(f"Malformed visible-text call at {m.start()}") from error
        yield name, args

def clean_block(s):
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    lines = s.split("\n")
    out = []
    for ln in lines:
        ln = ln.replace("\t", "")
        ln = ln.strip(" ")
        out.append(ln)
    # drop leading / trailing empties
    while out and out[0] == "":
        out.pop(0)
    while out and out[-1] == "":
        out.pop()
    s = "".join(out)
    s = s.rstrip("　")
    return s

def apply_macros(s):
    s = s.replace("@Vs00", MAIN_SEI).replace("@Vs01", MAIN_MEI)
    s = s.replace("主人公名前", MAIN_MEI)
    s = s.replace("@K", "").replace("@I", "")
    return s

def strip_blank_marks(s):
    # 富文本/占位：本作无 <fs> 类标记，保守剥除全角包裹符外的控制串
    s = s.replace("_r", "")  # 仅出现在 stMsg 的 '…' 串里，已另行转行
    return s

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    rows = []
    counts = {"files": 0, "messages": 0, "choices": 0}
    for sub in ("game", "news", "special"):
        for file in sorted((source / sub).glob("*.lua")):
            counts["files"] += 1
            for command, arguments in iter_calls(str(file)):
                if command in {"Msg", "stMsg"}:
                    index = 1 if command == "Msg" else 2
                    if len(arguments) <= index or arguments[index][0] != "str":
                        raise ValueError(f"Dynamic/invalid message: {file.name}/{command}")
                    value = arguments[index][1]
                    if command == "stMsg":
                        value = value.replace("_r", "\n")
                    value = apply_macros(clean_block(value))
                    if value:
                        rows.append(value)
                        counts["messages"] += 1
                elif command == "MsgSelect":
                    for kind, value in arguments:
                        if kind != "str":
                            raise ValueError("Dynamic choice needs separate inspection")
                        value = apply_macros(clean_block(value))
                        if value:
                            rows.append(value)
                            counts["choices"] += 1
    write_rows(output, rows, audit, **counts, complete_lua_parser=False)

if __name__ == "__main__":
    main()
