"""Classify native string candidates and non-scenario text carriers."""
from collections import Counter
import re
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from project import *
from build_bws_patch import CPK
from a64_refs import refs

def utf8_strings(data):
    matcher = re.compile(b'(?:[\\x09\\x0a\\x0d\\x20-\\x7e]|[\\xc2-\\xdf][\\x80-\\xbf]|[\\xe0-\\xef][\\x80-\\xbf]{2}|[\\xf0-\\xf4][\\x80-\\xbf]{3}){2,}\\x00')
    for match in matcher.finditer(data):
        try:
            text = match[0][:-1].decode('utf-8')
        except UnicodeDecodeError:
            continue
        if KANA.search(text) or re.search('[㐀-鿿]', text):
            yield {'offset': match.start(), 'text': text}

def main():
    image = (WORK / 'main.flat').read_bytes()
    nso = (WORK / 'main').read_bytes()
    text_size = struct.unpack_from('<I', nso, 24)[0]
    native = list(utf8_strings(image))
    xref = refs(image, text_size)
    starts = {r['offset'] for r in native}
    for r in native:
        offset = r['offset']
        end = offset + len(r['text'].encode())
        r['code_refs'] = [hex(k) for k, v in xref.items() if v == offset]
        r['interior_code_refs'] = [{'instruction': hex(k), 'offset': v - offset} for k, v in xref.items() if offset < v <= end]
        r['data_refs'] = [hex(at) for at in range(text_size, len(image) - 7, 8) if struct.unpack_from('<Q', image, at)[0] == offset]
    save(WORK / 'surface_discovery/native_strings.json', native)
    print('Native text_size', hex(text_size), 'Japanese/kanji strings', len(native))
    for r in native:
        print(hex(r['offset']), r['code_refs'], r['data_refs'], repr(r['text']))
    records = []
    for archive_name in ('SYSTEM.CPK', 'GAME_01.CPK', 'GAME_02.CPK'):
        archive = CPK(str(WORK / 'resources' / archive_name))
        try:
            for entry in archive.entries:
                if not entry['name'].lower().endswith(('.gbin', '.gstr', '.txt', '.dat', '.csv')):
                    continue
                data = archive.raw(entry)
                strings = list(utf8_strings(data))
                if not strings:
                    continue
                records.append({'archive': archive_name, 'file': entry['name'], 'bytes': len(data), 'signature': data[:16].hex(), 'footer': data[-64:].hex(), 'strings': strings})
        finally:
            archive.f.close()
    save(WORK / 'surface_discovery/resource_text_candidates.json', records)
    print('RESOURCE CANDIDATES', [(r['archive'], r['file'], len(r['strings'])) for r in records])
    listings = []
    for archive_name in ('SYSTEM.CPK', 'GAME_01.CPK', 'GAME_02.CPK'):
        archive = CPK(str(WORK / 'resources' / archive_name))
        try:
            listings.extend(({'archive': archive_name, 'file': r['name'], 'bytes': r['ExtractSize']} for r in archive.entries))
        finally:
            archive.f.close()
    save(WORK / 'surface_discovery/resource_inventory.json', listings)
    dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for label, start, end in (('body call', 271840, 272160), ('body draw', 269248, 269544), ('body config', 268544, 268992), ('name', 274816, 274992)):
        print(label)
        for ins in dis.disasm(image[start:end], start):
            print(hex(ins.address), ins.mnemonic, ins.op_str)
if __name__ == '__main__':
    main()
