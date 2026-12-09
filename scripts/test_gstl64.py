"""Synthetic, resource-free checks for the guarded 64-bit GSTL subset."""
import struct
import unittest
from _lib import gstl64


def fixture():
    pool_bytes = b''
    offsets = {}
    for s in ('IDS_HELP', '文字の速度。', 'IDS_BACK', '戻る'):
        offsets[s] = len(pool_bytes)
        pool_bytes += s.encode('utf-8')+b'\0'
    types = 64+2*24
    pool = types+12
    h = [int.from_bytes(b'GSTL','little'),1,16,4,1,64,2,24,3,types,4,pool,8,0,0,0]
    return (struct.pack('<16I',*h)
            +struct.pack('<3Q',offsets['IDS_HELP'],0x123456789abc,offsets['文字の速度。'])
            +struct.pack('<3Q',offsets['IDS_BACK'],9,offsets['戻る'])
            +struct.pack('<6H',5,0,0,8,5,16)+pool_bytes+b'\0'*7)


class TableTests(unittest.TestCase):
    def test_noop_is_byte_exact(self):
        raw=fixture()
        self.assertEqual(gstl64.rewrite(raw,{}),(raw,[]))

    def test_append_preserves_ids_keys_old_pool_and_tail(self):
        raw=fixture();before=gstl64.read(raw)
        out,changed=gstl64.rewrite(raw,{'IDS_HELP':'设置文字速度。😀'})
        after=gstl64.read(out)
        self.assertEqual(changed,['IDS_HELP'])
        self.assertEqual(after['rows'][0]['value'],'设置文字速度。😀')
        self.assertEqual(after['rows'][0]['id'],0x123456789abc)
        self.assertEqual(after['rows'][1],before['rows'][1])
        self.assertEqual(out[before['header'][11]:before['pool_end']],raw[before['header'][11]:before['pool_end']])
        self.assertEqual(out[after['pool_end']:],b'\0'*7)
        self.assertIn('文字の速度。'.encode(),out)

    def test_shared_new_value_gets_one_pool_entry(self):
        out,_=gstl64.rewrite(fixture(),{'IDS_HELP':'确认','IDS_BACK':'确认'})
        table=gstl64.read(out)
        self.assertEqual(table['header'][10],5)
        self.assertEqual(table['rows'][0]['value_offset'],table['rows'][1]['value_offset'])

    def test_empty_value_and_unknown_key(self):
        out,_=gstl64.rewrite(fixture(),{'IDS_HELP':''})
        self.assertEqual(gstl64.read(out)['rows'][0]['value'],'')
        with self.assertRaises(ValueError):gstl64.rewrite(fixture(),{'ABSENT':'任意'})
        with self.assertRaises(ValueError):gstl64.rewrite(fixture(),{'IDS_HELP':'中\0文'})

    def test_malformed_variants_fail(self):
        for at,value in ((48,4),(28,32),(36,0xffffffff),(40,0xffffffff)):
            raw=bytearray(fixture());struct.pack_into('<I',raw,at,value)
            with self.subTest(at=at),self.assertRaises(ValueError):gstl64.read(bytes(raw))
        raw=bytearray(fixture());struct.pack_into('<Q',raw,64+16,1)
        with self.assertRaises(ValueError):gstl64.read(bytes(raw))
        with self.assertRaises(ValueError):gstl64.read(fixture()[:-1]+b'x')
        with self.assertRaises(ValueError):gstl64.read(b'GSTL')
        raw=bytearray(fixture());struct.pack_into('<Q',raw,88,0)
        with self.assertRaises(ValueError):gstl64.read(bytes(raw))


if __name__=='__main__':unittest.main()
