import os, sys, struct, zlib, mmap
from typing import List, Union

class Node(struct.Struct):

    def __init__(self, data, offset, recursive=True):
        super().__init__('<IB3B2I')
        self.data = data
        self.indexoffset = offset
        self.nameoffset, self.datatype, d1, d2, d3, self.dataoffset, self.datasize = self.unpack_from(data[offset:])
        self.datazsize = d1 + (d2 << 8) + (d3 << 16)
        self.subtree = None
        nstart = self.nameoffset
        nend = data.find(b'\x00', nstart)
        self.name = data[nstart:nend].decode('latin1')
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

def flatten(root: Tree):
    out = []
    stack = [(None, '')]
    for n in root.nodes:
        out.append((n, ''))
    res = []

    def rec(tree, path):
        for n in tree.nodes:
            p = path + '/' + n.name
            if n.subtree is not None:
                res.append((p + '/', n))
                rec(n.subtree, p)
            else:
                res.append((p, n))
    rec(root, '')
    return res

def main():
    p = sys.argv[1]
    fd = os.open(p, os.O_RDONLY)
    data = mmap.mmap(fd, 0, access=mmap.ACCESS_READ)
    magic, version, hsize, hashm = struct.unpack_from('<4I', data, 0)
    print('magic', struct.pack('<I', magic), 'version', version, 'hsize', hsize, 'hash', hex(hashm))
    root = Tree(data, 16)
    print('root count', root.count)
    items = flatten(root)
    print('total items', len(items))
    files = [x for x in items if x[1].subtree is None]
    print('files', len(files))
    print('--- top 40 ---')
    for pth, n in items[:40]:
        print(f'{n.datatype:2d} z{n.datazsize:>9} s{n.datasize:>9} @{n.dataoffset:>10} {pth}')
    print('--- all top-level names ---')
    for n in root.nodes:
        print(' ', n.datatype, n.name, 'sub:', n.subtree.count if n.subtree else '-')
    os.close(fd)
if __name__ == '__main__':
    main()
