"""Read the SD command stream of the SZ_GAME disc, retaining source offsets."""
import struct
from collections import Counter, deque


def uint(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def string(data, offset):
    end = data.index(0, offset)
    value = data[offset:end].decode('cp932')
    if value.encode('cp932') != data[offset:end] or any(ord(char) < 32 for char in value):
        raise ValueError(f'Invalid string at {offset:x}')
    return value, end + 1


def parse(data, labels):
    sizes = {0x0a:5,0x0b:5,0x17:6,0x1a:10,0x1b:10,0x1c:10,0x20:1,0x29:1,
             0x31:5,0x35:1,0x37:36,0x3d:14,0x46:5,0x4c:10,0x51:1,0x52:6,0x53:6,
             0x56:5,0x58:1,0x61:5,0x69:5,0x6a:16,0x6b:1,0x6d:6,0x6e:1,0x6f:1,
             0x71:31,0x72:21,0x73:6,0x74:20,0x75:1,0x77:10,0x79:10,0x7c:5,0x7d:5,
             0x86:1,0x8c:10,0x9f:10,0x65:29,0x5a:5,0x9c:1,0x9d:1,0x9e:6,0x7a:5}
    files = {0x3a:(6,0),0x45:(1,5),0x47:(5,5),0x4b:(6,5),0x7b:(1,0),0x90:(1,5),0x91:(6,5),0x94:(16,0)}
    instructions = {}
    records = []
    targets = []
    voice = None
    pos = 0
    trace = deque(maxlen=6)
    while pos < len(data):
        start = pos
        code = data[pos]
        trace.append(f'{pos:x}/{code:02x}')
        instructions[start] = code
        if code in sizes:
            pos += sizes[code]
            if code in (10,11,49):
                value = uint(data, start+1)
                targets.append((start, labels[value] if code == 11 else value))
        elif code in files:
            prefix, suffix = files[code]
            path, pos = string(data, start+prefix)
            if not path.isascii() or '.' not in path:
                raise ValueError((trace, path))
            pos += suffix
            if code == 0x47:
                voice = (start, uint(data,start+1), path, pos)
        elif code == 0x1d:
            count = uint(data,start+5)
            pos += 9 + count*4
            for index in range(count):
                targets.append((start,labels[uint(data,start+9+index*4)]))
        elif code == 0x0c:
            pos = start + 1
            while True:
                if data[pos] != 1 or data[pos+5] != 3 or data[pos+10] != 0:
                    raise ValueError(trace)
                pos += 15
                if data[pos:pos+6] == b'\x02\x02\0\0\0\x31':
                    pos += 5
                    break
                if data[pos] != 3 or uint(data,pos+1) not in (0,1):
                    raise ValueError(trace)
                pos += 5
        elif code == 0x27:
            ident = uint(data,start+1)
            name,pos = string(data,start+5)
            count = data[pos]
            pos += 1
            parts = []
            for index in range(count):
                text,pos = string(data,pos)
                parts.append(text)
            if data[pos] != 0x29 or not any(parts):
                raise ValueError(trace)
            pos += 1
            records.append(dict(offset=start,end=pos,id=ident,name=name,parts=parts,
                                voice=voice[:3] if voice and voice[3]==start else None))
        elif code == 0x32:
            count = data[start+1]
            pos = start+2+count*4
            for index in range(count):
                label = uint(data,start+2+index*4)
                targets.append((start,labels[label]))
                offset = pos
                text,pos = string(data,pos)
                records.append(dict(offset=start,field=offset,end=pos,option=index+1,
                                    label=label,target=labels[label],name='',parts=[text]))
            if data[pos] != 0x33:
                raise ValueError(trace)
            pos += 1
        else:
            raise ValueError((trace, data[start:start+60].hex(' ')))
    if pos != len(data):
        raise ValueError('trailing bytes')
    broken = [(hex(src),hex(dst)) for src,dst in targets if dst not in instructions]
    if broken:
        raise ValueError((len(broken),broken[:10]))
    return records, instructions, targets


if __name__ == '__main__':
    from pathlib import Path
    for stem in ('title','main'):
        try:
            rows, stream, refs = parse(Path(stem+'.sd').read_bytes(),struct.unpack('<4096I',Path(stem+'.lb').read_bytes()))
            print(stem,len(rows),len(stream),len(refs),Counter(stream.values()))
        except Exception as error:
            raise ValueError(stem) from error
