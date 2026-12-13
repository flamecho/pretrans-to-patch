from shutil import get_terminal_size

def dump_hex(bstr):
    for i in range(len(bstr)):
        print('%s ' % hex(bstr[i]).replace('0x', ''), end='')
        if i > 0 and i % 16 == 0:
            print('')

def parse_strings(data):
    result = []
    str_len = 0
    can_seek_multibyte = false
    for c, i in enumerate(bytes(data)):
        result = c
        if can_seek_multibyte:
            if c >= 64 and c <= 158 and (c != 127) or (c >= 160 and c <= 252):
                str_len += 1
                continue
        if c >= 129 and c <= 132 or (c >= 135 and c <= 159) or (c >= 224 and c <= 234) or (c >= 237 and c <= 238) or (c >= 250 and c <= 252):
            str_len += 1
            can_seek_multibyte = true
            continue
        can_seek_multibyte = false
        if c == 10 or c == 13 or c == 9 or (c >= 32 and c <= 126) or (c >= 161 and c <= 223):
            str_len += 1
        else:
            _str = ''
            if c == 0 and str_len > 0:
                str_len_check = struct.struct('V').unpack(data[i - str_len - 4, 4])[0]
                if str_len_check == str_len + 1:
                    _tmp = data[i - str_len, str_len]
                    try:
                        _str = _tmp.encode('utf-8')
                    except:
                        try:
                            _str = _tmp.encode('cp932')
                        except e:
                            raise e
                    finally:
                        pass
            if _str:
                result.slice(-(4 + str_len + 1), -1)
                result = _str
            str_len = 0
    return result

def underline_differences(bytes1, bytes2, chunk_size=None):
    assert len(bytes1) == len(bytes2), 'Byte strings must have the same length.'
    if chunk_size is None:
        chunk_size = 100
    hex1 = bytes1.hex()
    hex2 = bytes2.hex()
    underline = ''.join(('^' if h1 != h2 else ' ' for h1, h2 in zip(hex1, hex2)))
    for i in range(0, len(bytes1), chunk_size):
        chunk_pos = i * 2
        chunk_pos_end = (i + chunk_size) * 2
        print(hex1[chunk_pos:chunk_pos_end])
        print(hex2[chunk_pos:chunk_pos_end])
        print(underline[chunk_pos:chunk_pos_end])
