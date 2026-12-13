import os, sys, struct, zlib, mmap
from typing import List

class Node(struct.Struct):

    def __init__(self, data, offset, recursive=True):
        super().__init__('<IB3B2I')
        self.data = data
        self.indexoffset = offset
        self.nameoffset, self.datatype, d1, d2, d3, self.dataoffset, self.datasize = self.unpack_from(data[offset:])
        self.datazsize = d1 + (d2 << 8) + (d3 << 16)
        self.subtree = None
        nend = data.find(b'\x00', self.nameoffset)
        self.name = bytes(data[self.nameoffset:nend]).decode('latin1')
        if recursive and self.datatype == 1:
            self.subtree = Tree(data, self.dataoffset)

class Tree(struct.Struct):

    def __init__(self, data, offset):
        super().__init__('<4I')
        self.data = data
        self.indexoffset = offset
        self.count, _, _, _ = self.unpack_from(data[offset:])
        self.nodes: List[Node] = []
        for i in range(self.count):
            self.nodes.append(Node(data, offset + self.size + i * 16))

def flatten(root):
    res = []

    def rec(tree, path):
        for n in tree.nodes:
            p = path + '/' + n.name
            if n.subtree is not None:
                rec(n.subtree, p)
            else:
                res.append((p, n))
    rec(root, '')
    return res

def get_content(data, n):
    if n.datatype & 2:
        return zlib.decompress(bytes(data[n.dataoffset:n.dataoffset + n.datazsize]))
    return bytes(data[n.dataoffset:n.dataoffset + n.datasize])

def extract(inpath, outdir, recursive_nested=True, log=print):
    fd = os.open(inpath, os.O_RDONLY)
    data = mmap.mmap(fd, 0, access=mmap.ACCESS_READ)
    magic, version, hsize, hashm = struct.unpack_from('<4I', data, 0)
    root = Tree(data, 16)
    items = flatten(root)
    names = []
    nested = []
    for p, n in items:
        content = get_content(data, n)
        dest = os.path.join(outdir, p.replace('\\', '/').lstrip('/'))
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'wb') as f:
            f.write(content)
        names.append((p, n.datatype, n.datasize, n.datazsize, len(content)))
        if content[:4] == b'CDAR':
            nested.append(dest)
    os.close(fd)
    log(f'extracted {len(items)} files -> {outdir}; nested CDAR: {len(nested)}')
    for d in nested:
        sub = d + '.extracted'
        log('  nested ->', d)
        extract(d, sub, recursive_nested=False, log=log)
    return names
if __name__ == '__main__':
    inp = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else 'OUT'
    names = extract(inp, out)
    with open(os.path.join(out, '_cdvdar_index.txt'), 'w', encoding='utf-8') as f:
        for p, dt, ds, dz, al in names:
            f.write(f'{dt}\t{ds}\t{dz}\t{al}\t{p}\n')
    print('done')
