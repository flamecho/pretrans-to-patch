"""Synthetic AVM2 boundary/index regressions; contains no game data."""
import unittest
import air_abc as A


class ABCBoundaries(unittest.TestCase):
    def test_s32_is_var_u32_twos_complement_not_sleb(self):
        self.assertEqual(A.s32v(bytes([0x64]), 0), (100, 1))
        self.assertEqual(A.s32v(bytes([0xff, 0xff, 0xff, 0xff, 0x0f]), 0), (-1, 5))

    def test_string_indices_reserve_zero(self):
        abc = object.__new__(A.ABC)
        abc.strs = ['first', 'last']
        self.assertEqual(abc.s(0), '')
        self.assertEqual(abc.s(1), 'first')
        self.assertEqual(abc.s(2), 'last')
        self.assertEqual(abc.s(3), '?3')

    def test_metadata_advances_into_following_trait(self):
        abc = object.__new__(A.ABC)
        # trait: QName 1, method+metadata, disp 0, method 2,
        # two metadata indexes (1 and 128), then a complete slot trait.
        abc.d = bytes([1, 0x41, 0, 2, 2, 1, 0x80, 1,
                       2, 0, 1, 0, 0])
        traits, end = abc._traits(0, 2)
        self.assertEqual(end, len(abc.d))
        self.assertEqual(traits[0][2]['meta'], [1, 128])
        self.assertEqual(traits[1], (2, 0, {'slot': 1, 'type': 0}))

    def test_lookupswitch_targets_relative_to_opcode(self):
        abc = object.__new__(A.ABC)
        # nop; lookupswitch default +8, max case 0, sole target -1.
        code = bytes([2, 0x1b, 8, 0, 0, 0, 0xff, 0xff, 0xff])
        ins = A.disasm(abc, code)
        self.assertIn('default=@0009 cases=@0000', ins[1][1])


if __name__ == '__main__':
    unittest.main()
