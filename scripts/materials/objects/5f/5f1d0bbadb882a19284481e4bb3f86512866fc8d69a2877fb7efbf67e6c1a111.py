import sys, struct, collections
TAGNAMES = {0: 'End', 1: 'ShowFrame', 2: 'DefineShape', 4: 'PlaceObject', 5: 'RemoveObject', 6: 'DefineBits', 7: 'DefineButton', 9: 'SetBackgroundColor', 10: 'DefineFont', 11: 'DefineText', 12: 'DoAction', 13: 'DefineFontInfo', 14: 'DefineSound', 15: 'StartSound', 20: 'DefineBitsLossless', 21: 'DefineBitsJPEG2', 22: 'DefineShape2', 24: 'Protect', 26: 'PlaceObject2', 28: 'RemoveObject2', 32: 'DefineShape3', 33: 'DefineText2', 34: 'DefineButton2', 35: 'DefineBitsJPEG3', 36: 'DefineBitsLossless2', 37: 'DefineEditText', 39: 'DefineSprite', 43: 'FrameLabel', 45: 'SoundStreamHead2', 46: 'DefineMorphShape', 48: 'DefineFont2', 56: 'ExportAssets', 57: 'ImportAssets', 59: 'DoInitAction', 60: 'DefineVideoStream', 61: 'VideoFrame', 62: 'DefineFontInfo2', 64: 'EnableDebugger2', 65: 'ScriptLimits', 69: 'FileAttributes', 70: 'PlaceObject3', 73: 'DefineFontAlignZones', 75: 'DefineFont3', 76: 'SymbolClass', 77: 'Metadata', 78: 'DefineScalingGrid', 82: 'DoABC', 83: 'DefineShape4', 84: 'DefineMorphShape2', 86: 'DefineSceneAndFrameLabelData', 87: 'DefineBinaryData', 88: 'DefineFontName'}

def parse(fn):
    d = open(fn, 'rb').read()
    sig = d[:3]
    ver = d[3]
    flen = struct.unpack_from('<I', d, 4)[0]
    print('sig', sig, 'ver', ver, 'len', flen, 'actual', len(d))
    pos = 8
    nbits = d[pos] >> 3
    rectbits = 5 + nbits * 4
    pos += (rectbits + 7) // 8
    fr = struct.unpack_from('<H', d, pos)[0]
    pos += 2
    fc = struct.unpack_from('<H', d, pos)[0]
    pos += 2
    print('frameRate', fr / 256, 'frames', fc)
    tags = []
    while pos + 2 <= len(d):
        th = struct.unpack_from('<H', d, pos)[0]
        pos += 2
        code = th >> 6
        ln = th & 63
        if ln == 63:
            ln = struct.unpack_from('<I', d, pos)[0]
            pos += 4
        tags.append((code, pos, ln))
        pos += ln
    c = collections.Counter((t[0] for t in tags))
    for code, n in c.most_common(40):
        print(f"{code:4d} {TAGNAMES.get(code, '?'):24s} {n}")
    print('total tags', len(tags))
    return (d, tags)
if __name__ == '__main__':
    parse(sys.argv[1])
