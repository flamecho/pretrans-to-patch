# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Read text-dumped Godot 4 OptimizedTranslation resources without execution.

Hash and Smaz decoding follow Godot 4.3 (MIT) / smaz (BSD).

Public preparation: the third-party algorithm/table portions named in catalog.json are omitted; their call sites require a separately acquired compatible provider. No platform/title key database is bundled."""

def _pretrans_external(variable, symbol, *args, **kwargs):
    """Load an explicitly selected adapter; no third-party algorithm is bundled."""
    import os, importlib
    module = os.environ.get(variable)
    if not module:
        raise ImportError('Provide a separately acquired compatible adapter module in ' + variable + '; symbol: ' + symbol)
    return getattr(importlib.import_module(module), symbol)(*args, **kwargs)
import re, base64

def fnv(s, d=0):
    if d == 0:
        d = 16777619
    for c in s.encode('utf-8'):
        d = (d * 16777619 ^ c) & 4294967295
    return d

def unsmaz(*args, **kwargs):
    return _pretrans_external('PRETRANS_PROVIDER_816753B598B4', 'unsmaz', *args, **kwargs)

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
