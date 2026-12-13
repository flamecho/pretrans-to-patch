"""Silent Moon (Boys3): ACT text plus structured SPT message records."""
import argparse
from pathlib import Path
import re
import struct
from output_guard import prepare,write_rows

def read_spt(data):
    if len(data)<4:
        raise ValueError("SPT has no count")
    count=struct.unpack_from("<I",data)[0]
    if len(data)!=4+count*32:
        raise ValueError("SPT record table does not close")
    return [struct.unpack_from("<8I",data,4+i*32) for i in range(count)]

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    rows=[]; missing=[]; messages=options=0
    for letter in "ABCDEFGH":
        file=source/("ACT_"+letter+".txt")
        if not file.is_file():
            raise ValueError("Expected all ACT_A..H text files")
        lines=file.read_bytes().decode("cp932").split("\r\n")
        seen=set()
        for line in lines:
            match=re.match(r"\*\*\*(SC|SL)_([A-Z]\d{4})_(\d+)",line)
            if not match:
                continue
            kind,base_id,script_id=match.groups()
            name=base_id+"_"+script_id+".spt"
            if name in seen:
                continue
            seen.add(name)
            if not (source/name).is_file():
                missing.append(name)
                continue
            for op,p1,p2,p3,offset,count,p6,p7 in read_spt((source/name).read_bytes()):
                if op!=1:
                    continue
                if offset+count>len(lines):
                    raise ValueError(f"SPT line range exceeds {file.name}: {name}")
                body=lines[offset:offset+count]
                if p1!=0x0d:
                    body=body[1:]
                if not body:
                    continue
                if kind=="SL":
                    values=[value for value in body if value.strip()]
                    rows.extend(values); options+=len(values)
                else:
                    value=body[0]+"".join(part[1:] if part.startswith("　") else part for part in body[1:])
                    if value.strip():
                        rows.append(value); messages+=1
    if missing:
        raise ValueError(f"Referenced SPT files missing: {sorted(set(missing))}")
    write_rows(output,rows,audit,messages=messages,choices=options)

if __name__ == "__main__":
    main()
