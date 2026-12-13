"""Read text-dumped Godot 4 OptimizedTranslation resources without execution.

Hash and Smaz decoding follow Godot 4.3 (MIT) / smaz (BSD).
The fixed Smaz reverse codebook and upstream notices are added on archival.
"""
import re, base64
CODEBOOK = [' ', 'the', 'e', 't', 'a', 'of', 'o', 'and', 'i', 'n', 's', 'e ', 'r', ' th', ' t', 'in', 'he', 'th', 'h', 'he ', 'to', '\r\n', 'l', 's ', 'd', ' a', 'an', 'er', 'c', ' o', 'd ', 'on', ' of', 're', 'of ', 't ', ', ', 'is', 'u', 'at', '   ', 'n ', 'or', 'which', 'f', 'm', 'as', 'it', 'that', '\n', 'was', 'en', '  ', ' w', 'es', ' an', ' i', '\r', 'f ', 'g', 'p', 'nd', ' s', 'nd ', 'ed ', 'w', 'ed', 'http://', 'for', 'te', 'ing', 'y ', 'The', ' c', 'ti', 'r ', 'his', 'st', ' in', 'ar', 'nt', ',', ' to', 'y', 'ng', ' h', 'with', 'le', 'al', 'to ', 'b', 'ou', 'be', 'were', ' b', 'se', 'o ', 'ent', 'ha', 'ng ', 'their', '"', 'hi', 'from', ' f', 'in ', 'de', 'ion', 'me', 'v', '.', 've', 'all', 're ', 'ri', 'ro', 'is ', 'co', 'f t', 'are', 'ea', '. ', 'her', ' m', 'er ', ' p', 'es ', 'by', 'they', 'di', 'ra', 'ic', 'not', 's, ', 'd t', 'at ', 'ce', 'la', 'h ', 'ne', 'as ', 'tio', 'on ', 'n t', 'io', 'we', ' a ', 'om', ', a', 's o', 'ur', 'li', 'll', 'ch', 'had', 'this', 'e t', 'g ', 'e\r\n', ' wh', 'ere', ' co', 'e o', 'a ', 'us', ' d', 'ss', '\n\r\n', '\r\n\r', '="', ' be', ' e', 's a', 'ma', 'one', 't t', 'or ', 'but', 'el', 'so', 'l ', 'e s', 's,', 'no', 'ter', ' wa', 'iv', 'ho', 'e a', ' r', 'hat', 's t', 'ns', 'ch ', 'wh', 'tr', 'ut', '/', 'have', 'ly ', 'ta', ' ha', ' on', 'tha', '-', ' l', 'ati', 'en ', 'pe', ' re', 'there', 'ass', 'si', ' fo', 'wa', 'ec', 'our', 'who', 'its', 'z', 'fo', 'rs', '>', 'ot', 'un', '<', 'im', 'th ', 'nc', 'ate', '><', 'ver', 'ad', ' we', 'ly', 'ee', ' n', 'id', ' cl', 'ac', 'il', '</', 'rt', ' wi', 'div', 'e, ', ' it', 'whi', ' ma', 'ge', 'x', 'e c', 'men', '.com']

def fnv(s, d=0):
    if d == 0:
        d = 16777619
    for c in s.encode('utf-8'):
        d = (d * 16777619 ^ c) & 4294967295
    return d

def unsmaz(raw, expected):
    out = bytearray()
    i = 0
    while i < len(raw):
        c = raw[i]
        i += 1
        if c < 254:
            out.extend(CODEBOOK[c].encode('ascii'))
        elif c == 254:
            out.append(raw[i])
            i += 1
        else:
            n = raw[i] + 1
            i += 1
            out.extend(raw[i:i + n])
            i += n
    assert i == len(raw) and len(out) == expected
    return bytes(out)

class Translation:

    def __init__(self, text):
        assert 'type="OptimizedTranslation"' in text and 'locale = "ja"' in text

        def ints(n):
            return [int(x) & 4294967295 for x in re.search('^' + n + ' = PackedInt32Array\\(([^)]*)\\)', text, re.M)[1].split(',')]
        self.ht = ints('hash_table')
        self.bt = ints('bucket_table')
        self.data = base64.b64decode(re.search('^strings = PackedByteArray\\("([A-Za-z0-9+/=]*)"\\)', text, re.M)[1], validate=True)
        self.entries = {}
        self.used = set()
        for p in self.ht:
            if p == 4294967295:
                continue
            n, d = self.bt[p:p + 2]
            for i in range(n):
                h, o, z, orig = self.bt[p + 2 + i * 4:p + 6 + i * 4]
                raw = self.data[o:o + z]
                assert len(raw) == z
                val = raw if z == orig else unsmaz(raw, orig)
                if val.endswith(b'\x00'):
                    val = val[:-1]
                val = val.decode('utf-8')
                self.entries[p, h] = val

    def get(self, key, default=None):
        p = self.ht[fnv(key) % len(self.ht)]
        if p == 4294967295:
            return default
        d = self.bt[p + 1]
        h = fnv(key, d)
        k = (p, h)
        if k not in self.entries:
            return default
        self.used.add(k)
        return self.entries[k]
