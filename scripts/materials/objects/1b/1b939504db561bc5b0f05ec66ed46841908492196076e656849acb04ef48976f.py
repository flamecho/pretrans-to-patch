raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
body = open(_ptp_config.value('input_48bb8b12dc'), 'rb').read()
b0 = body[0]
nbits = b0 >> 3
rectbits = 5 + 4 * nbits
rectbytes = (rectbits + 7) // 8
pos = rectbytes
frate = struct.unpack('<H', body[pos:pos + 2])[0] / 256.0
fcnt = struct.unpack('<H', body[pos + 2:pos + 4])[0]
pos += 4
print('rectbytes', rectbytes, 'fps', frate, 'frames', fcnt, 'start', pos)
tags = []
end = len(body)
while pos < end:
    if pos + 2 > end:
        break
    code_len = struct.unpack('<H', body[pos:pos + 2])[0]
    code = code_len >> 6
    ln = code_len & 63
    pos += 2
    if ln == 63:
        ln = struct.unpack('<I', body[pos:pos + 4])[0]
        pos += 4
    tags.append((code, pos, ln))
    pos += ln
    if code == 0:
        break
c = collections.Counter((t[0] for t in tags))
print('tags', len(tags))
for k, v in c.most_common(40):
    print(k, v, 'totalbytes', sum((t[2] for t in tags if t[0] == k)))
names = {0: 'End', 9: 'SetBGColor', 11: 'DefineText', 37: 'DefineEditText', 39: 'DefineSprite', 82: 'DoABC', 72: 'DoABC(72)', 12: 'DoAction', 59: 'DoInitAction', 26: 'PlaceObject2', 1: 'ShowFrame', 43: 'FrameLabel', 56: 'ExportAssets', 69: 'FileAttributes', 76: 'SymbolClass', 48: 'DefineFont2', 75: 'DefineFont3', 88: 'DefineFontName', 73: 'DefineFontAlignZones', 62: 'DefineFontInfo2', 34: 'DefineButton2', 7: 'DefineButton', 32: 'DefineShape3', 22: 'DefineShape2', 2: 'DefineShape', 83: 'DefineShape4', 20: 'DefineBitsLossless', 36: 'DefineBitsLossless2', 21: 'DefineBitsJPEG2', 35: 'DefineBitsJPEG3', 90: 'DefineBitsJPEG4', 87: 'DefineBinaryData', 77: 'Metadata', 65: 'ScriptLimits', 64: 'EnableDebugger2', 60: 'DefineVideoStream', 24: 'Protect', 45: 'DefineSound', 14: 'DefineSound', 70: 'PlaceObject3'}
for k, v in c.most_common(60):
    print(f"{k:4d} {names.get(k, '?'):22s} cnt={v:6d} bytes={sum((t[2] for t in tags if t[0] == k))}")
print('last tag', tags[-1])
