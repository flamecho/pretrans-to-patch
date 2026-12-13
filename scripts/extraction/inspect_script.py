"""显式选择已证方言，导出原生结构和精确字节跨度；不推测显示角色或写回。"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

from _lib.kuv_tables import parse_kuv


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def span(raw, start, end):
    if not 0 <= start <= end <= len(raw):
        raise ValueError("字节跨度越界")
    data = raw[start:end]
    return {"start": start, "end": end, "bytes": len(data), "sha256": digest(data), "raw_hex": data.hex()}


def scr3(raw, *, final_nul=False):
    if len(raw) < 16 or raw[:8] != b"SCR 3.00":
        raise ValueError("只支持16字节头的SCR 3.00；先核对版本")
    end = len(raw)
    if final_nul:
        if end == 16 or raw[-1] != 0:
            raise ValueError("声明单NUL尾部，但输入末尾不符")
        end -= 1
    rows = []
    pos = 16
    sizes = {0: 1, 1: 4, 2: 2, 4: 2, 5: 4, 6: 2, 7: 2, 8: 2}
    while pos < end:
        if pos + 6 > end:
            raise ValueError(f"SCR3指令头截断：{pos:#x}")
        op, size, ident = struct.unpack_from("<HHH", raw, pos)
        stop = pos + size
        if size < 6 or stop > end:
            raise ValueError(f"SCR3指令长度越界：{pos:#x}")
        args = []
        cursor = pos + 6
        while cursor < stop:
            kind = raw[cursor]
            begin = cursor
            cursor += 1
            value_start = cursor
            if kind == 3:
                nul = raw.find(b"\0", cursor, stop)
                if nul < 0:
                    raise ValueError(f"SCR3字符串未在指令内终止：{cursor:#x}")
                text = raw[cursor:nul].decode("cp932", "strict")
                cursor = nul + 1
                value = {"text": text, "encoding": "cp932", "text_span": span(raw, value_start, nul)}
            else:
                if kind not in sizes or cursor + sizes[kind] > stop:
                    raise ValueError(f"未知/截断SCR3操作数：{begin:#x}, type={kind:#x}")
                cursor += sizes[kind]
                value = {"value_hex": raw[value_start:cursor].hex()}
            args.append({"type": kind, "span": span(raw, begin, cursor), **value})
        rows.append({"index": len(rows), "opcode": op, "native_id": ident,
                     "span": span(raw, pos, stop), "arguments": args,
                     "role": "操作数候选；须按当前显示消费者判定"})
        pos = stop
    return {"header": span(raw, 0, 16), "records": rows,
            "tail": span(raw, end, len(raw)), "consumed_bytes": len(raw),
            "scope": "SCR3结构；不恢复调用顺序、默认姓名、点击或正文筛选"}


def kuv(raw):
    pool, calls, counts = parse_kuv(raw)
    header = struct.unpack_from("<24I", raw)
    descriptor, count, pool_start = header[3], header[4], header[16]
    if descriptor + count * 8 > pool_start:
        raise ValueError("KUV描述符区和字符串池重叠")
    strings = []
    for index, text in enumerate(pool):
        offset, length = struct.unpack_from("<II", raw, descriptor + index * 8)
        strings.append({"index": index, "text": text, "descriptor": span(raw, descriptor + index * 8, descriptor + index * 8 + 8),
                        "span": span(raw, pool_start + offset, pool_start + offset + length + 2), "encoding": "utf-16-le"})
    records = []
    begin = header[18] + 9
    for index, call in enumerate(calls):
        end = call["offset"] + 4
        records.append({"index": index, **call, "span": span(raw, begin, end),
                        "role": "原生调用；默认名及显示边界另证"})
        begin = end
    return {"header": span(raw, 0, header[3]), "strings": strings, "records": records,
            "code_span": span(raw, header[18], len(raw)), "consumed_bytes": len(raw), "opcode_counts": counts,
            "scope": "KUV完整压栈/调用子集；保留命令及参数，不展开默认名或合并消息"}


def inspect(raw, format, *, final_nul=False):
    if format not in {"scr3", "kuv"}:
        raise ValueError("未知显式方言")
    if final_nul and format != "scr3":
        raise ValueError("--final-nul只用于已独立确认的SCR3单NUL尾部")
    result = scr3(raw, final_nul=final_nul) if format == "scr3" else kuv(raw)
    return {"schema": "pretrans-native-inspection/1", "format": format, "source_bytes": len(raw),
            "source_sha256": digest(raw), "runtime_tested": False, "writeback_supported": False, **result}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="已解包且已识别的单个脚本")
    parser.add_argument("--format", choices=("scr3", "kuv"), required=True, help="按当前头/指令证据选择，不自动猜方言")
    parser.add_argument("--out", type=Path, required=True, help="不存在的结构JSON")
    parser.add_argument("--final-nul", action="store_true", help="SCR3已证逻辑指令后恰好有一个NUL")
    args = parser.parse_args(argv)
    if args.out.exists() or args.out.resolve() == args.source.resolve():
        parser.error("输出必须为独立新文件")
    result = inspect(args.source.read_bytes(), args.format, final_nul=args.final_nul)
    result["source_name"] = args.source.name
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"status": "PASS", "format": args.format, "records": len(result["records"]),
                      "source_sha256": result["source_sha256"], "runtime_tested": False}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, struct.error) as error:
        raise SystemExit("结构检查失败：" + str(error))
